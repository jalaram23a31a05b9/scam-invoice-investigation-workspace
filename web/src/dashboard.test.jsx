import React from "react";
import { render, screen, cleanup } from "@testing-library/react";
import { test, expect, afterEach } from "vitest";
import { Summary } from "./overview";
import { Table, Badge, Session, Upload } from "./core";
afterEach(cleanup);
test("Metric values and destinations reflect API counts", () => {
  render(
    <Summary data={{ analyzed: 83, suspicious: 5, high: 2, pending: 12 }} />,
  );
  expect(screen.getByText("83").closest("a").hash).toEqual("#invoices");
  expect(screen.getByText("5").closest("a").hash).toContain("flagged");
  expect(screen.getByText("2").closest("a").hash).toContain("high");
});
test("empty state instead of fabricated entries", () => {
  render(<Table rows={[]} />);
  expect(screen.getByText("No matching invoices yet.")).toBeTruthy();
});
test("risk accessible without colour", () => {
  render(<Badge value="needs_review" />);
  expect(screen.getByText("Needs review")).toBeTruthy();
});
test("zero is different from unscored", () => {
  render(
    <Table
      rows={[
        { id: "aaa", score: 0, band: "Low" },
        { id: "bbb", status: "queued", score: null },
      ]}
    />,
  );
  expect(screen.getByText("0")).toBeTruthy();
  expect(screen.getByText("Queued")).toBeTruthy();
});
