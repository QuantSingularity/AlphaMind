import { render, screen } from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import AlternativeDataScreen from "../../screens/AlternativeDataScreen";
import { researchService } from "../../services/researchService";

jest.mock("../../services/researchService", () => ({
  researchService: { getAlternativeDataSources: jest.fn() },
}));

const renderScreen = () =>
  render(
    <PaperProvider>
      <AlternativeDataScreen />
    </PaperProvider>,
  );

describe("AlternativeDataScreen", () => {
  beforeEach(() => jest.clearAllMocks());

  it("lists modules and says no live feed is connected", async () => {
    researchService.getAlternativeDataSources.mockResolvedValue([
      {
        id: "sat",
        name: "Satellite Imagery",
        type: "satellite",
        status: "inactive",
        description: "Parking-lot counts",
        requires: "A provider API key",
        module: "code/alt_data/satellite.py",
      },
    ]);
    renderScreen();
    expect(await screen.findByText("Satellite Imagery")).toBeTruthy();
    expect(screen.getByText("Not connected")).toBeTruthy();
    expect(screen.getByText("No live feed is connected.")).toBeTruthy();
    expect(screen.getByText("A provider API key")).toBeTruthy();
    expect(screen.getByText("Connected feeds")).toBeTruthy();
  });

  it("shows connected feeds and their data points", async () => {
    researchService.getAlternativeDataSources.mockResolvedValue([
      {
        id: "s",
        name: "Sent",
        type: "sentiment",
        status: "active",
        dataPoints: 1200,
      },
    ]);
    renderScreen();
    expect(await screen.findByText("Connected")).toBeTruthy();
    expect(screen.getByText("1,200")).toBeTruthy();
  });

  it("shows an error with retry when the sources cannot load", async () => {
    researchService.getAlternativeDataSources.mockRejectedValue(new Error("x"));
    renderScreen();
    expect(
      await screen.findByText(/could not load the alternative data sources/),
    ).toBeTruthy();
  });

  it("shows an empty state with no sources", async () => {
    researchService.getAlternativeDataSources.mockResolvedValue([]);
    renderScreen();
    expect(await screen.findByText("No data sources configured")).toBeTruthy();
  });
});
