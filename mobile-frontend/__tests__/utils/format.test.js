import {
  drawdownOrNA,
  formatCurrency,
  formatNumber,
  formatPercentage,
  formatSignedCurrency,
  initialsOf,
  numOrNA,
  timeAgo,
} from "../../utils/format";

describe("format helpers", () => {
  it("formats currency and signed currency", () => {
    expect(formatCurrency(1234.5)).toBe("$1,234.50");
    expect(formatCurrency(-3.2)).toBe("-$3.20");
    expect(formatSignedCurrency(15)).toBe("+$15.00");
    expect(formatSignedCurrency(-3.2)).toBe("-$3.20");
  });

  it("prints N/A for unmeasured values", () => {
    expect(formatPercentage(null)).toBe("N/A");
    expect(numOrNA(undefined)).toBe("N/A");
    expect(drawdownOrNA(null)).toBe("N/A");
    expect(formatNumber("abc")).toBe("N/A");
  });

  it("formats measured values", () => {
    expect(formatPercentage(0.1234)).toBe("12.34%");
    expect(numOrNA(1.256)).toBe("1.26");
    expect(drawdownOrNA(0.227)).toBe("-22.7%");
    expect(formatNumber(1200)).toBe("1,200");
  });

  it("derives initials", () => {
    expect(initialsOf("Jane Doe")).toBe("JD");
    expect(initialsOf("jane.doe@example.com")).toBe("JD");
    expect(initialsOf("")).toBe("U");
  });

  it("describes elapsed time", () => {
    expect(timeAgo(new Date().toISOString())).toBe("just now");
    expect(timeAgo(new Date(Date.now() - 5 * 60000).toISOString())).toBe(
      "5 min ago",
    );
    expect(timeAgo("nope")).toBe("-");
  });
});
