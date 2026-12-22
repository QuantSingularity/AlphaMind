import { RUN_COLUMNS, runsToCsv } from "../../utils/csv";

describe("runsToCsv", () => {
  it("writes a header and one quoted row per run", () => {
    const csv = runsToCsv([
      { id: "r1", symbol: "SPY", totalReturn: 0.12, sharpeRatio: null },
    ]);
    const [header, row] = csv.split("\r\n");
    expect(header).toBe(RUN_COLUMNS.join(","));
    expect(row.startsWith('"r1"')).toBe(true);
    expect(row.split(",")).toHaveLength(RUN_COLUMNS.length);
  });

  it("escapes quotes", () => {
    expect(runsToCsv([{ id: 'a"b' }])).toContain('"a""b"');
  });

  it("neutralises spreadsheet formulas", () => {
    const row = runsToCsv([
      { id: "=SUM(A1)", symbol: "-cmd", priceSource: "@x" },
    ]).split("\r\n")[1];
    expect(row).toContain(`"'=SUM(A1)"`);
    expect(row).toContain(`"'-cmd"`);
    expect(row).toContain(`"'@x"`);
  });

  it("does not treat negative numbers as formulas", () => {
    expect(runsToCsv([{ id: "r", totalReturn: -0.2 }])).toContain('"-0.2"');
  });
});
