"""Test infrastructure assumptions using synthetic inputs and an isolated database.

Never reads DATABASE_URL. Creates a temporary cluster with SCRAM on a
random loopback port. No external listeners or live invoice files.
"""

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path


def run(*args, cwd=None, timeout=40):
    p = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{args[0]} failed with {p.returncode}: {p.stderr[-800:]}")
    return p.stdout.strip()


def documents():
    from PIL import Image
    from reportlab.pdfgen.canvas import Canvas

    with tempfile.TemporaryDirectory() as location:
        sample = Path(location) / "synthetic.pdf"
        doc = Canvas(str(sample), pagesize=(520, 180))
        doc.setFont("Helvetica", 24)
        doc.drawString(32, 110, "INVOICE 4826")
        doc.drawString(32, 64, "TOTAL 3750.00")
        doc.showPage()
        doc.save()
        native = run("pdftotext", sample, "-")
        run("pdftoppm", "-singlefile", "-r", "180", "-png", sample, "scan", cwd=location)
        with Image.open(Path(location) / "scan.png") as im:
            im.convert("RGB").save(Path(location) / "scan.jpg", quality=90)
        outputs = {"PDF text": native}
        for ext in ("png", "jpg"):
            outputs[ext.upper()] = run(
                "tesseract", f"scan.{ext}", "stdout", "-l", "eng", "--psm", "6", cwd=location
            )
        for source, text in outputs.items():
            if not all(s in text for s in ("4826", "3750.00")):
                raise RuntimeError(f"{source}: synthetic number or total was lost")
            print(f"PASS  {source} recovered the two expected values")


def database(bindir):
    from sqlalchemy import URL, create_engine, text

    if os.name != "posix" or os.geteuid() == 0:
        raise RuntimeError("Use a non-root Linux account or WSL for the PostgreSQL probe.")

    def binary(name):
        exe = str(Path(bindir).resolve() / name) if bindir else shutil.which(name)
        if not exe:
            raise RuntimeError(f"{name} missing. Specify --pg-bin for a PostgreSQL installation.")
        return exe

    with tempfile.TemporaryDirectory(prefix="review-", dir="/tmp") as directory:
        data = Path(directory) / "cluster"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        password = secrets.token_urlsafe(32)
        pwfile = Path(directory) / "bootstrap"
        pwfile.write_text(password)
        run(
            binary("initdb"),
            "-D",
            data,
            "--auth=scram-sha-256",
            "--username=probe",
            "--pwfile",
            pwfile,
            "--encoding=UTF8",
            "--locale=C",
            "--no-sync",
        )
        pwfile.unlink()
        options = (
            f"-p {port} -h 127.0.0.1 -c unix_socket_directories='' "
            "-c jit=off -c shared_buffers=16MB"
        )
        ctl = binary("pg_ctl")
        log = Path(directory) / "server.log"
        try:
            run(ctl, "-D", data, "-l", log, "-o", options, "-w", "start")
        except RuntimeError:
            if log.exists():
                print(log.read_text()[-1200:])
            raise
        try:
            url = URL.create(
                "postgresql+psycopg",
                username="probe",
                password=password,
                database="postgres",
                host="127.0.0.1",
                port=port,
            )
            engine = create_engine(url, pool_size=2, max_overflow=0)
            try:
                with engine.begin() as c:
                    c.exec_driver_sql("CREATE EXTENSION vector")
                    print(
                        "PASS  PostgreSQL",
                        c.exec_driver_sql("SHOW server_version").scalar_one(),
                        "/ pgvector",
                        c.exec_driver_sql(
                            "SELECT extversion FROM pg_extension WHERE extname='vector'"
                        ).scalar_one(),
                    )
                    c.exec_driver_sql(
                        "CREATE TABLE sample(id int primary key, scope int, v vector(3))"
                    )
                    c.exec_driver_sql(
                        "INSERT INTO sample VALUES (1,1,'[0,1,0]'),"
                        "(2,1,'[1,0.2,0]'),(3,2,'[1,0,0]')"
                    )
                    nearest = c.execute(
                        text(
                            "SELECT id FROM sample WHERE scope=:workspace "
                            "ORDER BY v <=> '[1,0,0]' LIMIT 1"
                        ),
                        {"workspace": 1},
                    ).scalar_one()
                    if nearest != 2:
                        raise RuntimeError("A closer vector outside the requested scope won")
                    print(
                        "PASS  Scoped nearest-neighbour query omitted a closer out-of-scope vector"
                    )
                claim = "SELECT id FROM sample ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED"
                with engine.begin() as a, engine.begin() as b:
                    ids = (
                        a.exec_driver_sql(claim).scalar_one(),
                        b.exec_driver_sql(claim).scalar_one(),
                    )
                    if ids != (1, 2):
                        raise RuntimeError("Concurrent claim conflict")
                    print("PASS  Two transactions claimed distinct rows while both held locks")
            finally:
                engine.dispose()
        finally:
            run(ctl, "-D", data, "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=("documents", "database", "all"))
    parser.add_argument("--pg-bin", help="Directory containing initdb and pg_ctl")
    args = parser.parse_args()
    if args.check in ("documents", "all"):
        documents()
    if args.check in ("database", "all"):
        database(args.pg_bin)
