import { render } from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import EquityChart, { buildPath } from "../../components/EquityChart";

describe("buildPath", () => {
  it("returns an empty path for no data", () => {
    expect(buildPath([], 100, 50, 0, 1)).toBe("");
  });

  it("starts with M and runs left to right across the width", () => {
    const d = buildPath([1, 2, 3], 100, 50, 1, 3);
    expect(d.startsWith("M0.0,")).toBe(true);
    expect(d).toContain("L100.0,");
  });

  it("puts the maximum at the top and minimum at the bottom", () => {
    const d = buildPath([0, 10], 100, 100, 0, 10, 4);
    expect(d).toBe("M0.0,96.0 L100.0,4.0");
  });

  it("does not divide by zero for a flat series", () => {
    expect(buildPath([5, 5, 5], 90, 40, 5, 5)).not.toContain("NaN");
  });
});

describe("EquityChart", () => {
  it("renders with an accessible label", () => {
    const { getByLabelText } = render(
      <PaperProvider>
        <EquityChart values={[1, 2, 3]} accessibilityLabel="Test chart" />
      </PaperProvider>,
    );
    expect(getByLabelText("Test chart")).toBeTruthy();
  });
});
