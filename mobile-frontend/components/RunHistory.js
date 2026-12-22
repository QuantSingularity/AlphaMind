import { useEffect } from "react";
import { Share, StyleSheet, View } from "react-native";
import { Text, useTheme } from "react-native-paper";
import { useDispatch, useSelector } from "react-redux";
import { fetchRunHistory } from "../store/slices/strategiesSlice";
import { runsToCsv } from "../utils/csv";
import { formatPercentage } from "../utils/format";
import RunLabel from "./RunLabel";

// Completed backtest runs stored on a strategy, as bars of total return around
// zero. Same view as RunHistory in web-frontend/src/components/StrategyLab.tsx;
// the CSV goes out through the system share sheet instead of a download.
export default function RunHistory({ id }) {
  const theme = useTheme();
  const dispatch = useDispatch();
  const styles = createStyles(theme);
  const entry = useSelector((state) => state.strategies.runs[id]);

  useEffect(() => {
    if (!entry) dispatch(fetchRunHistory(id));
  }, [dispatch, id, entry]);

  if (!entry) return <Text style={styles.muted}>Loading runs…</Text>;
  if (entry.failed) {
    return (
      <Text accessibilityRole="alert" style={styles.error}>
        {entry.message || "Could not load run history."}
      </Text>
    );
  }

  const runs = entry.runs.filter((r) => r.status === "completed");
  if (!runs.length) {
    return <Text style={styles.muted}>No completed runs yet.</Text>;
  }

  const scale = Math.max(...runs.map((r) => Math.abs(r.totalReturn)), 0.0001);
  const exportCsv = () =>
    Share.share({ title: "backtest-runs.csv", message: runsToCsv(runs) });

  return (
    <View>
      <View style={styles.head}>
        <Text style={styles.title}>Total return by run</Text>
        <Text style={styles.link} onPress={exportCsv}>
          Share CSV
        </Text>
      </View>
      <Text style={styles.muted}>
        Zero is at the center. Compare runs with the same dates, instruments and
        price source. Model returns cover the held-out period only.
      </Text>
      {runs.map((r) => (
        <View key={r.id} style={styles.run}>
          <RunLabel run={r} />
          <View style={styles.barRow}>
            <View style={styles.track} accessibilityElementsHidden>
              <View style={styles.zero} />
              <View
                style={[
                  styles.bar,
                  {
                    backgroundColor:
                      r.totalReturn < 0
                        ? theme.colors.error
                        : theme.colors.success,
                    width: `${(Math.abs(r.totalReturn) * 50) / scale}%`,
                    [r.totalReturn < 0 ? "right" : "left"]: "50%",
                  },
                ]}
              />
            </View>
            <Text style={styles.value}>{formatPercentage(r.totalReturn)}</Text>
          </View>
          <Text style={styles.muted}>
            Sharpe {r.sharpeRatio == null ? "N/A" : r.sharpeRatio.toFixed(2)} ·
            Drawdown {formatPercentage(r.maxDrawdown)} · Round trips{" "}
            {r.totalTrades ?? "N/A"}
          </Text>
        </View>
      ))}
    </View>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    bar: { borderRadius: 2, height: "100%", position: "absolute" },
    barRow: { alignItems: "center", flexDirection: "row", gap: 12 },
    error: { color: theme.colors.error, fontSize: 13 },
    head: { flexDirection: "row", justifyContent: "space-between" },
    link: { color: theme.colors.primary, fontSize: 13, fontWeight: "700" },
    muted: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      lineHeight: 17,
      marginTop: 4,
    },
    run: {
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      marginTop: 14,
      paddingTop: 12,
    },
    title: { color: theme.colors.onSurface, fontSize: 15, fontWeight: "700" },
    track: {
      backgroundColor: theme.colors.surfaceVariant,
      borderRadius: 4,
      flex: 1,
      height: 12,
    },
    value: {
      color: theme.colors.onSurface,
      fontSize: 13,
      fontVariant: ["tabular-nums"],
      fontWeight: "700",
      minWidth: 64,
      textAlign: "right",
    },
    zero: {
      backgroundColor: theme.colors.onSurfaceVariant,
      height: "100%",
      left: "50%",
      position: "absolute",
      width: 1,
    },
  });
