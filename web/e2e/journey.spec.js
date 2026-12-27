import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { resolve } from "node:path";
import { readFileSync } from "node:fs";
test("synthetic registration, upload, worker, review, cases, chat and PDF", async ({
  page,
  request,
}) => {
  if (process.env.ALLOW_TEST_DB !== "1")
    throw Error("Use an isolated demo database");
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const shot = async (name) => {
    if (process.env.CAPTURE === "1")
      await page.screenshot({
        path: resolve("../docs/screens/" + name + ".png"),
        animations: "disabled",
      });
  };
  const email = randomUUID() + "@example.org",
    password = randomUUID();
  const button = (name) => page.getByRole("button", { name, exact: true });
  const input = (n) => page.getByLabel(n, { exact: true });
  await page.goto("/");
  await page.evaluate(() => document.fonts.ready);
  await shot("welcome");
  await button("Create account").click();
  await input("Full name").fill("Avery Lane");
  await input("Email address").fill(email);
  await input("Password").fill(password);
  await button("Create account").click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await button("Upload invoice").click();
  const file = (i) => resolve("../tmp/synthetic/sample-" + i + ".pdf");
  if (process.env.CHECK_DEMO === "1") {
    for (const label of ["Reference PDF", "Changed payment PDF"]) {
      const href = await page
        .getByRole("link", { name: label })
        .getAttribute("href");
      const example = await request.get(href);
      expect(example.ok()).toBeTruthy();
      expect((await example.body()).subarray(0, 5).toString()).toBe("%PDF-");
    }
  }
  await input("Select document").setInputFiles(file(1));
  await button("Upload & analyze").click();
  await expect(page.getByRole("heading", { name: "CP-4826" })).toBeVisible();
  await button("Set vendor reference").click();
  await button("Confirm reference").click();
  await expect(button("Recorded as reference")).toBeVisible();
  const result = await request.post("/api/v1/auth/login", {
    data: { email, password },
  });
  const headers = { Authorization: "Bearer " + (await result.json()).token };
  const call = async (path, options = {}) => {
    const r = await request.fetch("/api/v1" + path, { headers, ...options });
    expect(r.ok(), await r.text()).toBeTruthy();
    return r.json();
  };
  const ids = [];
  for (let n = 2; n <= 8; n++) {
    const info = await call("/invoices", {
      method: "POST",
      multipart: {
        file: {
          name: "sample.pdf",
          mimeType: "application/pdf",
          buffer: readFileSync(file(n)),
        },
      },
    });
    ids.push(info.id);
    await expect
      .poll(async () => (await call("/invoices/" + info.id)).status, {
        timeout: 30000,
      })
      .toBe("analyzed");
  }
  for (let n of [3, 5]) {
    await call("/investigations", {
      method: "POST",
      data: { title: "Review reference " + n, invoices: [ids[n]] },
    });
  }
  await page.goto("/#invoices/" + ids.at(-1));
  await expect(page.getByText("Critical", { exact: true })).toBeVisible();
  await expect(page.getByRole("img", { name: "Invoice page 1" })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await shot("invoice");
  await button("Open case").click();
  await input("Case title").fill("Confirm changed payment details");
  await button("Open investigation").click();
  await input("Case note").fill(
    "Requested confirmation through a known contact.",
  );
  await button("Save note").click();
  await expect(page.getByText("Note added", { exact: true })).toBeVisible();
  const download = page.waitForEvent("download");
  await button("Export PDF").click();
  expect((await download).suggestedFilename()).toMatch(/pdf$/);
  await button("Ask assistant").click();
  await input("Question").fill("Why was this invoice flagged?");
  await button("Send question").click();
  await expect(page.locator(".message.assistant")).toBeVisible();
  await page.getByRole("link", { name: "Overview" }).click();
  await expect(page.locator(".metric").first()).toContainText("8");
  await expect(page.locator("tbody tr")).toHaveCount(5);
  await page.evaluate(() => document.fonts.ready);
  await shot("overview");
  await button("Toggle theme").click();
  await shot("dark");
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(button("Open menu")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await shot("mobile");
  await button("Open menu").click();
  await button("Sign out").click();
  await expect(page.getByText("Welcome back")).toBeVisible();
  expect(errors).toEqual([]);
});
