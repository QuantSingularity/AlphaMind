import { useState } from "react";
import { ScrollView, StyleSheet, View } from "react-native";
import { Button, Text, TextInput, useTheme } from "react-native-paper";
import { researchService } from "../services/researchService";
import { formatPercentage } from "../utils/format";
import RunLabel from "./RunLabel";

const bps = (raw, label) => {
  const text = String(raw ?? "").trim();
  const n = Number(text);
  if (text === "" || !Number.isFinite(n) || n < 0 || n > 200) {
    return { error: `${label} must be from 0 to 200 basis points.` };
  }
  return { value: n };
};

// Runs every SPY rule and buy-and-hold on one price snapshot, using the dates
// and capital from the backtest form. Leaves saved runs unchanged. Mirrors
// Comparison in web-frontend/src/components/Comparison.tsx.
export default function CompareSpy({ startDate, endDate, initialCapital }) {
  const theme = useTheme();
  const styles = createStyles(theme);
  const [open, setOpen] = useState(false);
  const [commission, setCommission] = useState("10");
  const [slippage, setSlippage] = useState("1");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const [report, setReport] = useState(null);

  const compare = async () => {
    const c = bps(commission, "Commission");
    const s = bps(slippage, "Slippage");
    if (c.error || s.error) {
      setError(c.error || s.error);
      return;
    }
    setError(null);
    setPending(true);
    try {
      setReport(
        await researchService.compareSpy({
          startDate,
          endDate,
          initialCapital,
          commissionBps: c.value,
          slippageBps: s.value,
        }),
      );
    } catch (err) {
      setReport(null);
      setError(err?.message || "The comparison could not be run.");
    } finally {
      setPending(false);
    }
  };

  return (
    <View style={styles.card}>
      <Text
        style={styles.summary}
        onPress={() => setOpen((v) => !v)}
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
      >
        {open ? "▾" : "▸"} Compare SPY strategies
      </Text>
      {open && (
        <View>
          <Text style={styles.muted}>
            Uses the dates and capital above for all available SPY rules and
            buy-and-hold. Signals fill at the next close. This comparison leaves
            saved runs unchanged.
          </Text>
          <View style={styles.row}>
            <TextInput
              mode="outlined"
              dense
              label="Commission (bp)"
              accessibilityLabel="Commission (bp)"
              value={commission}
              onChangeText={setCommission}
              keyboardType="decimal-pad"
              style={styles.input}
            />
            <TextInput
              mode="outlined"
              dense
              label="Slippage (bp)"
              accessibilityLabel="Slippage (bp)"
              value={slippage}
              onChangeText={setSlippage}
              keyboardType="decimal-pad"
              style={styles.input}
            />
          </View>
          <Button mode="contained" onPress={compare} disabled={pending}>
            {pending ? "Comparing…" : "Compare returns"}
          </Button>
          {!!error && (
            <Text accessibilityRole="alert" style={styles.error}>
              {error}
            </Text>
          )}
          {report && (
            <View style={styles.report}>
              <RunLabel run={report} />
              <Text style={styles.muted}>
                {report.commissionBps} bp commission · {report.slippageBps} bp
                slippage · Deterministic rules, no seed
              </Text>
              <ScrollView horizontal showsHorizontalScrollIndicator={false}>
                <View style={styles.table}>
                  <View style={styles.tr}>
                    {[
                      ["Rank", styles.cRank],
                      ["Strategy", styles.cName],
                      ["Return", styles.cNum],
                      ["Sharpe", styles.cNum],
                      ["Drawdown", styles.cNum],
                      ["Fills", styles.cNum],
                      ["Round trips", styles.cNum],
                    ].map(([label, cell]) => (
                      <Text key={label} style={[styles.th, cell]}>
                        {label}
                      </Text>
                    ))}
                  </View>
                  {report.rows.map((row, i) => (
                    <View key={`${row.name}-${i}`} style={styles.tr}>
                      <Text style={[styles.td, styles.cRank]}>{i + 1}</Text>
                      <Text style={[styles.tdName, styles.cName]}>
                        {row.name}
                      </Text>
                      <Text
                        style={[
                          styles.td,
                          styles.cNum,
                          {
                            color:
                              row.totalReturn < 0
                                ? theme.colors.error
                                : theme.colors.success,
                          },
                        ]}
                      >
                        {formatPercentage(row.totalReturn)}
                      </Text>
                      <Text style={[styles.td, styles.cNum]}>
                        {row.sharpeRatio == null
                          ? "N/A"
                          : row.sharpeRatio.toFixed(2)}
                      </Text>
                      <Text style={[styles.td, styles.cNum]}>
                        {formatPercentage(row.maxDrawdown)}
                      </Text>
                      <Text style={[styles.td, styles.cNum]}>{row.fills}</Text>
                      <Text style={[styles.td, styles.cNum]}>
                        {row.totalTrades ?? "N/A"}
                      </Text>
                    </View>
                  ))}
                </View>
              </ScrollView>
            </View>
          )}
        </View>
      )}
    </View>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    cName: { width: 150 },
    cNum: { textAlign: "right", width: 76 },
    cRank: { width: 40 },
    card: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      marginHorizontal: 16,
      marginTop: 4,
      padding: 16,
    },
    error: { color: theme.colors.error, fontSize: 13, marginTop: 10 },
    input: { backgroundColor: theme.colors.surface, flex: 1 },
    muted: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      lineHeight: 17,
      marginVertical: 10,
    },
    report: { marginTop: 16 },
    row: { flexDirection: "row", gap: 12, marginBottom: 12 },
    summary: { color: theme.colors.onSurface, fontSize: 15, fontWeight: "700" },
    table: { marginTop: 8 },
    td: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      paddingVertical: 10,
    },
    tdName: {
      color: theme.colors.onSurface,
      fontSize: 12,
      fontWeight: "600",
      paddingVertical: 10,
    },
    th: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 11,
      fontWeight: "700",
    },
    tr: {
      alignItems: "center",
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      flexDirection: "row",
    },
  });
