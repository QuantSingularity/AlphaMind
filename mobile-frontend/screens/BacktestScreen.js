import { useEffect, useMemo, useState } from "react";
import { ScrollView, StyleSheet, View } from "react-native";
import {
  ActivityIndicator,
  Button,
  Chip,
  Text,
  TextInput,
  useTheme,
} from "react-native-paper";
import { useDispatch } from "react-redux";
import CompareSpy from "../components/CompareSpy";
import EquityChart from "../components/EquityChart";
import RunLabel from "../components/RunLabel";
import { researchService } from "../services/researchService";
import {
  fetchStrategies,
  invalidateStrategy,
} from "../store/slices/strategiesSlice";
import {
  drawdownOrNA,
  formatCurrency,
  formatPercentage,
  numOrNA,
} from "../utils/format";

export default function BacktestScreen({ route }) {
  const theme = useTheme();
  const dispatch = useDispatch();
  const styles = useMemo(() => createStyles(theme), [theme]);

  const [strategies, setStrategies] = useState([]);
  const [strategyId, setStrategyId] = useState(null);
  const [startDate, setStartDate] = useState("2023-01-01");
  const [endDate, setEndDate] = useState("2024-01-01");
  const [capital, setCapital] = useState("100000");

  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    researchService
      .getStrategies()
      .then((list) => {
        if (!active) return;
        const arr = Array.isArray(list) ? list : [];
        setStrategies(arr);
        // Opened from a strategy ("Run a backtest"): preselect that one.
        const requested = route?.params?.strategyId;
        const preselected = arr.find((s) => s.id === requested);
        if (preselected) setStrategyId(preselected.id);
        else if (arr.length > 0) setStrategyId(arr[0].id);
      })
      .catch(() => active && setStrategies([]));
    return () => {
      active = false;
    };
  }, []);

  const runBacktest = async () => {
    if (!strategyId) {
      setError("Select a strategy to backtest.");
      return;
    }
    setError(null);
    setRunning(true);
    setResult(null);
    try {
      const res = await researchService.runBacktest(
        strategyId,
        startDate,
        endDate,
        Number(capital) || 0,
      );
      setResult(res);
      // The run is stored on the strategy: refresh its card, curve and
      // history (the web app invalidates the same queries).
      dispatch(invalidateStrategy(strategyId));
      dispatch(fetchStrategies());
    } catch (err) {
      setError(err?.message || "Backtest failed.");
    } finally {
      setRunning(false);
    }
  };

  // Backend figures are fractions (0.31 = 31%); null means not measurable
  // (for example no completed trades) and is shown as N/A.
  const metrics = result
    ? [
        {
          label: "Total Return",
          value: formatPercentage(result.totalReturn),
          tone: result.totalReturn >= 0 ? "pos" : "neg",
        },
        {
          label: "Annualised",
          value: formatPercentage(result.annualisedReturn),
          tone: result.annualisedReturn >= 0 ? "pos" : "neg",
        },
        {
          label: "Sharpe",
          value: numOrNA(result.sharpeRatio),
          tone: "neutral",
        },
        {
          label: "Sortino",
          value: numOrNA(result.sortinoRatio),
          tone: "neutral",
        },
        {
          label: "Max Drawdown",
          value: drawdownOrNA(result.maxDrawdown),
          tone: "neg",
        },
        {
          label: "Win Rate",
          value: formatPercentage(result.winRate),
          tone: "neutral",
        },
        {
          label: "Profit Factor",
          value: numOrNA(result.profitFactor),
          tone: "neutral",
        },
        {
          label: "Final Capital",
          value: formatCurrency(result.finalCapital),
          tone: "neutral",
        },
      ]
    : [];

  const curve = Array.isArray(result?.equityCurve) ? result.equityCurve : [];
  const equityValues = curve
    .map((p) => Number(p.equity))
    .filter(Number.isFinite);
  const benchmarkValues = curve.some((p) => p.benchmark != null)
    ? curve.map((p) => Number(p.benchmark))
    : null;

  const toneColor = (tone) =>
    tone === "pos"
      ? theme.colors.success
      : tone === "neg"
        ? theme.colors.error
        : theme.colors.onSurface;

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <View style={styles.hero}>
        <Text style={styles.title}>Backtesting</Text>
        <Text style={styles.subtitle}>
          Simulate a strategy over a historical window
        </Text>
      </View>

      <View style={styles.section}>
        <Text style={styles.label}>Strategy</Text>
        {strategies.length === 0 ? (
          <Text style={styles.hint}>
            No strategies available. Connect the API to load strategies.
          </Text>
        ) : (
          <View style={styles.chipRow}>
            {strategies.map((s) => (
              <Chip
                key={s.id}
                selected={s.id === strategyId}
                showSelectedOverlay
                onPress={() => setStrategyId(s.id)}
                style={styles.chip}
              >
                {s.name ?? s.id}
              </Chip>
            ))}
          </View>
        )}
      </View>

      <View style={styles.section}>
        <View style={styles.row}>
          <TextInput
            mode="outlined"
            label="Start date"
            value={startDate}
            onChangeText={setStartDate}
            placeholder="YYYY-MM-DD"
            style={styles.flexInput}
            autoCapitalize="none"
          />
          <TextInput
            mode="outlined"
            label="End date"
            value={endDate}
            onChangeText={setEndDate}
            placeholder="YYYY-MM-DD"
            style={styles.flexInput}
            autoCapitalize="none"
          />
        </View>
        <TextInput
          mode="outlined"
          label="Initial capital"
          value={capital}
          onChangeText={setCapital}
          keyboardType="numeric"
          left={<TextInput.Affix text="$" />}
          style={styles.input}
        />
        <Text style={styles.hint}>
          Single-symbol runs use 0.1% commission and 1 bp slippage per fill.
          DDPG uses turnover costs.
        </Text>
        <Button
          mode="contained"
          onPress={runBacktest}
          disabled={running}
          style={styles.runButton}
          contentStyle={styles.runButtonContent}
        >
          {running ? "Running..." : "Run backtest"}
        </Button>
        {!!error && <Text style={styles.error}>{error}</Text>}
      </View>

      {running && (
        <View style={styles.loading}>
          <ActivityIndicator color={theme.colors.primary} />
          <Text style={styles.hint}>Simulating trades...</Text>
          <Text style={styles.hint}>
            A DDPG run trains a model and can take a few minutes.
          </Text>
        </View>
      )}

      <CompareSpy
        startDate={startDate}
        endDate={endDate}
        initialCapital={Number(capital) || 0}
      />

      {result && (
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Results</Text>
          <RunLabel run={result} />
          <View style={styles.metricGrid}>
            {metrics.map((m) => (
              <View key={m.label} style={styles.metricCard}>
                <Text style={styles.metricLabel}>{m.label}</Text>
                <Text
                  style={[styles.metricValue, { color: toneColor(m.tone) }]}
                >
                  {m.value}
                </Text>
              </View>
            ))}
          </View>
          {equityValues.length > 1 && (
            <View style={styles.chartCard}>
              <Text style={styles.chartTitle}>Equity curve vs benchmark</Text>
              <EquityChart
                values={equityValues}
                benchmark={benchmarkValues}
                height={190}
                showRange
                formatValue={(v) => `$${(v / 1000).toFixed(0)}k`}
                accessibilityLabel="Backtest equity curve versus benchmark"
              />
              <Text style={styles.hint}>Strategy vs benchmark (grey line)</Text>
            </View>
          )}
        </View>
      )}
    </ScrollView>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    chartCard: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      marginTop: 4,
      padding: 16,
    },
    chartTitle: {
      color: theme.colors.onSurface,
      fontSize: 15,
      fontWeight: "700",
      marginBottom: 12,
    },
    chip: {
      marginBottom: 4,
    },
    chipRow: {
      flexDirection: "row",
      flexWrap: "wrap",
      gap: 8,
    },
    container: {
      backgroundColor: theme.colors.background,
      flexGrow: 1,
      paddingBottom: 32,
    },
    error: {
      color: theme.colors.error,
      fontSize: 13,
      marginTop: 12,
    },
    flexInput: {
      backgroundColor: theme.colors.surface,
      flex: 1,
      marginBottom: 12,
    },
    hero: {
      backgroundColor: theme.colors.surface,
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      paddingBottom: 18,
      paddingHorizontal: 16,
      paddingTop: 24,
    },
    hint: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
    },
    input: {
      backgroundColor: theme.colors.surface,
      marginBottom: 16,
    },
    label: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      fontWeight: "700",
      letterSpacing: 0.5,
      marginBottom: 10,
      textTransform: "uppercase",
    },
    loading: {
      alignItems: "center",
      gap: 10,
      paddingVertical: 24,
    },
    metricCard: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      marginBottom: 12,
      padding: 16,
      width: "48.5%",
    },
    metricGrid: {
      flexDirection: "row",
      flexWrap: "wrap",
      justifyContent: "space-between",
    },
    metricLabel: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 11,
      fontWeight: "600",
      letterSpacing: 0.5,
      marginBottom: 8,
      textTransform: "uppercase",
    },
    metricValue: {
      fontSize: 19,
      fontVariant: ["tabular-nums"],
      fontWeight: "800",
    },
    row: {
      flexDirection: "row",
      gap: 12,
    },
    runButton: {
      borderRadius: 8,
    },
    runButtonContent: {
      paddingVertical: 6,
    },
    section: {
      paddingHorizontal: 16,
      paddingVertical: 16,
    },
    sectionTitle: {
      color: theme.colors.onBackground,
      fontSize: 18,
      fontWeight: "700",
      marginBottom: 12,
    },
    subtitle: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
    },
    title: {
      color: theme.colors.onBackground,
      fontSize: 28,
      fontWeight: "800",
      letterSpacing: -0.5,
      marginBottom: 4,
    },
  });
