import { StyleSheet, View } from "react-native";
import { Text, useTheme } from "react-native-paper";
import { formatCurrency, formatPercentage } from "../utils/format";

// What a stored run measured: dates, capital, when it ran, the symbol and
// price source, and for the DDPG model its validation / test split and seed.
// Same label as RunLabel in web-frontend/src/components/StrategyLab.tsx.
export default function RunLabel({ run, style }) {
  const theme = useTheme();
  if (!run) return null;
  const line = [styles.line, { color: theme.colors.onSurfaceVariant }];

  return (
    <View style={[styles.wrap, style]} testID="run-label">
      <Text style={line}>
        {run.startDate} – {run.endDate} · {formatCurrency(run.initialCapital)}
      </Text>
      <Text style={line}>
        Run {run.completedAt?.slice(0, 10) ?? "N/A"} · {run.symbol ?? "N/A"} ·{" "}
        {run.priceSource ?? "Source unavailable"}
      </Text>
      {!!run.testStart && (
        <Text style={line}>
          Validation {formatPercentage(run.validationReturn)} · Test{" "}
          {run.testStart} – {run.testEnd}
        </Text>
      )}
      {run.seed != null && (
        <Text style={line}>
          Seed {run.seed} · {run.episodes} episodes × {run.maxSteps} steps
        </Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  line: { fontSize: 11, lineHeight: 16 },
  wrap: { marginBottom: 10 },
});
