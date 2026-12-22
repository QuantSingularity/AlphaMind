import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Modal,
  RefreshControl,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";
import { Button, Text, TextInput, useTheme } from "react-native-paper";
import { useDispatch, useSelector } from "react-redux";
import EquityChart from "../components/EquityChart";
import ErrorMessage from "../components/ErrorMessage";
import RunHistory from "../components/RunHistory";
import RunLabel from "../components/RunLabel";
import StrategyBuilder from "../components/StrategyBuilder";
import LoadingSpinner from "../components/LoadingSpinner";
import {
  BACKTEST_INSTRUMENT,
  BACKTEST_PERIOD,
  BACKTEST_RESULTS,
} from "../constants/backtestResults";
import {
  clearActionError,
  fetchEquityCurve,
  fetchStrategies,
  saveStrategyParameters,
  toggleStrategy,
} from "../store/slices/strategiesSlice";
import { drawdownOrNA, formatPercentage, numOrNA } from "../utils/format";

// Trading Strategies: the mobile twin of web-frontend/src/pages/Strategies.tsx.
// Cards or table of the backend's strategies, activate / deactivate, a detail
// sheet with the equity curve and editable parameters, and the reference
// backtests on real prices underneath.

// Win rate counts completed round trips; the RL agent rebalances weights
// instead, so it has none to count.
const winRateNote = (s) =>
  s.performance?.winRate == null && s.type === "rl_agent"
    ? "No round trips: the agent rebalances weights instead of buying and selling whole positions"
    : undefined;

const pctRet = (v, signed = false) =>
  `${signed && v > 0 ? "+" : ""}${(v * 100).toFixed(1)}%`;

function StatusPill({ status, styles, theme }) {
  const active = status === "active";
  return (
    <Text
      style={[
        styles.statusPill,
        {
          backgroundColor: active
            ? `${theme.colors.success}22`
            : theme.colors.surfaceVariant,
          color: active ? theme.colors.success : theme.colors.onSurfaceVariant,
        },
      ]}
    >
      {status}
    </Text>
  );
}

function StrategyCard({
  strategy,
  curveEntry,
  busy,
  onView,
  onToggle,
  onBacktest,
  styles,
  theme,
}) {
  const p = strategy.performance ?? {};
  const measured = [
    p.sharpeRatio,
    p.totalReturn,
    p.maxDrawdown,
    p.winRate,
  ].some((v) => v != null);
  const values = (curveEntry?.curve ?? []).map((pt) => Number(pt.value));
  const active = strategy.status === "active";

  const metrics = [
    { label: "Sharpe", value: numOrNA(p.sharpeRatio) },
    { label: "Return", value: formatPercentage(p.totalReturn) },
    { label: "Max DD", value: drawdownOrNA(p.maxDrawdown) },
    {
      label: "Win %",
      value: formatPercentage(p.winRate),
      note: winRateNote(strategy),
    },
  ];

  return (
    <View style={styles.card} testID={`strategy-card-${strategy.id}`}>
      <View style={styles.cardTop}>
        <View style={styles.flex}>
          <Text style={styles.cardTitle}>{strategy.name}</Text>
          <Text style={styles.cardType}>{strategy.type}</Text>
        </View>
        <StatusPill status={strategy.status} styles={styles} theme={theme} />
      </View>
      <Text style={styles.cardDesc}>
        {strategy.description} · {strategy.private ? "Private" : "Shared"}
      </Text>
      {!!strategy.latestRun && (
        <RunLabel run={strategy.latestRun} style={styles.runLabel} />
      )}

      <View style={styles.miniChart}>
        {values.length > 1 ? (
          <EquityChart
            values={values}
            height={90}
            accessibilityLabel={`${strategy.name} equity curve`}
          />
        ) : curveEntry ? (
          <View style={styles.noCurve}>
            <Text style={styles.noCurveText}>
              {measured
                ? "No equity curve stored for the last run"
                : "Not backtested yet"}
            </Text>
            <Text style={styles.linkText} onPress={() => onBacktest(strategy)}>
              Run a backtest
            </Text>
          </View>
        ) : (
          <View style={[styles.noCurve, styles.skeleton]} />
        )}
      </View>

      {!measured && (
        <Text style={styles.hintCenter}>
          Figures appear after the first backtest
        </Text>
      )}
      <View style={styles.metricRow}>
        {metrics.map((m) => (
          <View
            key={m.label}
            style={styles.metricBox}
            accessibilityHint={m.note}
          >
            <Text style={styles.metricLabel}>{m.label}</Text>
            <Text style={styles.metricValue}>{m.value}</Text>
          </View>
        ))}
      </View>
      {winRateNote(strategy) && (
        <Text style={styles.noteText}>{winRateNote(strategy)}</Text>
      )}

      <View style={styles.actionRow}>
        <Button
          mode="outlined"
          compact
          style={[styles.flex, styles.outlineBtn]}
          textColor={theme.colors.onSurfaceVariant}
          onPress={() => onView(strategy)}
        >
          View Details
        </Button>
        <Button
          mode="contained-tonal"
          compact
          style={styles.flex}
          buttonColor={
            active ? `${theme.colors.error}22` : `${theme.colors.success}22`
          }
          textColor={active ? theme.colors.error : theme.colors.success}
          disabled={busy}
          onPress={() => onToggle(strategy)}
        >
          {busy ? "Working..." : active ? "Deactivate" : "Activate"}
        </Button>
      </View>
    </View>
  );
}

function StrategyTable({ strategies, styles, theme }) {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false}>
      <View style={styles.table}>
        <View style={styles.tableHeader}>
          {[
            "Strategy",
            "Sharpe",
            "Return",
            "Max DD",
            "Win %",
            "Alpha",
            "Beta",
            "Status",
          ].map((h, i) => (
            <Text
              key={h}
              style={[styles.th, i === 0 ? styles.tcName : styles.tcNum]}
            >
              {h}
            </Text>
          ))}
        </View>
        {strategies.map((s) => (
          <View key={s.id} style={styles.tableRow}>
            <Text style={[styles.tdName, styles.tcName]}>{s.name}</Text>
            <Text
              style={[
                styles.td,
                styles.tcNum,
                { color: theme.colors.primary, fontWeight: "700" },
              ]}
            >
              {numOrNA(s.performance?.sharpeRatio)}
            </Text>
            <Text
              style={[styles.td, styles.tcNum, { color: theme.colors.success }]}
            >
              {formatPercentage(s.performance?.totalReturn)}
            </Text>
            <Text
              style={[styles.td, styles.tcNum, { color: theme.colors.error }]}
            >
              {drawdownOrNA(s.performance?.maxDrawdown)}
            </Text>
            <Text style={[styles.td, styles.tcNum]}>
              {formatPercentage(s.performance?.winRate)}
            </Text>
            <Text style={[styles.td, styles.tcNum]}>
              {formatPercentage(s.performance?.alpha)}
            </Text>
            <Text style={[styles.td, styles.tcNum]}>
              {numOrNA(s.performance?.beta)}
            </Text>
            <View style={styles.tcNum}>
              <StatusPill status={s.status} styles={styles} theme={theme} />
            </View>
          </View>
        ))}
      </View>
    </ScrollView>
  );
}

function StrategyDetail({
  strategy,
  curveEntry,
  busy,
  actionError,
  onClose,
  onSave,
  styles,
  theme,
}) {
  const [tab, setTab] = useState("equity");
  const [edits, setEdits] = useState({});
  const [saved, setSaved] = useState(false);
  const hasEdits = Object.keys(edits).length > 0;
  const p = strategy.performance ?? {};

  const curve = curveEntry?.curve ?? [];
  const values = curve.map((pt) => Number(pt.value));
  const benchmark = curve.some((pt) => pt.benchmark != null)
    ? curve.map((pt) => Number(pt.benchmark))
    : null;

  // Rolling drawdown from the equity curve (deterministic, as on web).
  const drawdowns = useMemo(() => {
    let peak = -Infinity;
    return values.map((v) => {
      peak = Math.max(peak, v);
      return peak > 0 ? ((v - peak) / peak) * 100 : 0;
    });
  }, [values]);

  const save = () => {
    // Keep each value's type: numbers stay numbers, true/false stay booleans.
    const parameters = { ...strategy.parameters };
    for (const [key, raw] of Object.entries(edits)) {
      const old = strategy.parameters[key];
      if (typeof old === "number" && raw.trim() !== "" && !isNaN(Number(raw))) {
        parameters[key] = Number(raw);
      } else if (typeof old === "boolean") {
        parameters[key] = raw.trim().toLowerCase() === "true";
      } else {
        parameters[key] = raw;
      }
    }
    setSaved(false);
    onSave(strategy.id, parameters).then((res) => {
      if (!res?.error) {
        setEdits({});
        setSaved(true);
      }
    });
  };

  const tabs = [
    ["equity", "Equity Curve"],
    ["rolling", "Rolling Drawdown"],
    ["params", "Parameters"],
    ["history", "History"],
  ];

  return (
    <Modal visible animationType="slide" onRequestClose={onClose}>
      <View style={styles.modal}>
        <View style={styles.modalHeader}>
          <View style={styles.flex}>
            <Text style={styles.modalTitle}>{strategy.name}</Text>
            <Text style={styles.cardDesc}>{strategy.description}</Text>
          </View>
          <Button compact onPress={onClose} accessibilityLabel="Close details">
            Close
          </Button>
        </View>

        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          style={styles.tabScroll}
          contentContainerStyle={styles.tabRow}
        >
          {tabs.map(([key, label]) => (
            <Text
              key={key}
              onPress={() => setTab(key)}
              style={[styles.tab, tab === key && styles.tabActive]}
            >
              {label}
            </Text>
          ))}
        </ScrollView>

        <ScrollView contentContainerStyle={styles.modalBody}>
          {tab === "equity" && (
            <View>
              <View style={styles.metricRow}>
                {[
                  [
                    "Total Return",
                    formatPercentage(p.totalReturn),
                    theme.colors.success,
                  ],
                  ["Sharpe", numOrNA(p.sharpeRatio), theme.colors.primary],
                  ["Max DD", drawdownOrNA(p.maxDrawdown), theme.colors.error],
                  ["Alpha", formatPercentage(p.alpha), theme.colors.primary],
                ].map(([label, value, color]) => (
                  <View key={label} style={styles.metricBox}>
                    <Text style={styles.metricLabel}>{label}</Text>
                    <Text style={[styles.metricValue, { color }]}>{value}</Text>
                  </View>
                ))}
              </View>
              {values.length > 1 ? (
                <View style={styles.bigChart}>
                  <EquityChart
                    values={values}
                    benchmark={benchmark}
                    height={240}
                    showRange
                    formatValue={(v) => v.toFixed(0)}
                    accessibilityLabel={`${strategy.name} equity curve versus S&P 500`}
                  />
                  <Text style={styles.legend}>
                    Strategy vs S&P 500 (grey line)
                    {curveEntry?.basis ? ` · ${curveEntry.basis}` : ""}
                  </Text>
                </View>
              ) : (
                <Text style={styles.emptyText}>
                  {curveEntry
                    ? "No equity curve yet. Run a backtest to measure one."
                    : "Loading equity curve…"}
                </Text>
              )}
            </View>
          )}

          {tab === "rolling" && (
            <View>
              <Text style={styles.sectionLabel}>Rolling drawdown (%)</Text>
              {drawdowns.length > 1 ? (
                <EquityChart
                  values={drawdowns}
                  height={200}
                  color={theme.colors.error}
                  showRange
                  formatValue={(v) => `${v.toFixed(1)}%`}
                  accessibilityLabel={`${strategy.name} rolling drawdown`}
                />
              ) : (
                <Text style={styles.emptyText}>
                  Drawdown appears once the strategy has an equity curve.
                </Text>
              )}
            </View>
          )}

          {tab === "history" && <RunHistory id={strategy.id} />}

          {tab === "params" && (
            <View>
              <Text style={styles.sectionLabel}>
                Edit the parameters and save. The next backtest uses the saved
                values; nothing retrains automatically.
              </Text>
              {Object.entries(strategy.parameters ?? {}).map(([key, value]) => (
                <View key={key} style={styles.paramRow}>
                  <Text style={styles.paramKey}>{key}</Text>
                  <TextInput
                    mode="outlined"
                    dense
                    style={styles.paramInput}
                    value={edits[key] ?? String(value)}
                    onChangeText={(t) => {
                      setSaved(false);
                      setEdits((prev) => ({ ...prev, [key]: t }));
                    }}
                    autoCapitalize="none"
                    accessibilityLabel={`Parameter ${key}`}
                  />
                </View>
              ))}
              {!!actionError && (
                <Text style={styles.errorText}>{actionError}</Text>
              )}
              {saved && !hasEdits && <Text style={styles.okText}>Saved</Text>}
              <View style={styles.actionRow}>
                <Button
                  mode="outlined"
                  style={styles.flex}
                  disabled={!hasEdits}
                  onPress={() => setEdits({})}
                >
                  Reset
                </Button>
                <Button
                  mode="contained"
                  style={styles.flex}
                  disabled={!hasEdits || busy}
                  onPress={save}
                >
                  {busy ? "Saving…" : "Save parameters"}
                </Button>
              </View>
            </View>
          )}
        </ScrollView>
      </View>
    </Modal>
  );
}

export default function StrategiesScreen({ navigation }) {
  const theme = useTheme();
  const dispatch = useDispatch();
  const styles = useMemo(() => createStyles(theme), [theme]);

  const { items, curves, loading, loaded, error, busyId, actionError } =
    useSelector((state) => state.strategies);
  const [view, setView] = useState("card");
  const [selectedId, setSelectedId] = useState(null);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    dispatch(fetchStrategies());
  }, [dispatch]);

  // Each card plots its strategy's curve: load any we do not have yet.
  useEffect(() => {
    items.forEach((s) => {
      if (!curves[s.id]) dispatch(fetchEquityCurve(s.id));
    });
  }, [items, curves, dispatch]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    await dispatch(fetchStrategies());
    setRefreshing(false);
  }, [dispatch]);

  const selected = items.find((s) => s.id === selectedId) ?? null;
  const activeCount = items.filter((s) => s.status === "active").length;

  const handleToggle = (s) =>
    dispatch(toggleStrategy({ id: s.id, status: s.status }));
  const handleBacktest = (s) =>
    navigation.navigate("Backtest", { strategyId: s.id });
  const handleSave = (id, parameters) =>
    dispatch(saveStrategyParameters({ id, parameters }));

  if (loading && !loaded)
    return <LoadingSpinner message="Loading strategies..." />;

  if (error && items.length === 0) {
    return (
      <ErrorMessage
        message="Unable to load strategies. Check that the backend is running."
        onRetry={() => dispatch(fetchStrategies())}
      />
    );
  }

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={onRefresh}
          colors={[theme.colors.primary]}
          tintColor={theme.colors.primary}
        />
      }
    >
      <View style={styles.hero}>
        <Text style={styles.title}>Trading Strategies</Text>
        <Text style={styles.subtitle}>
          {activeCount} active of {items.length} strategies
        </Text>
        <View style={styles.toggleRow}>
          {["card", "table"].map((v) => (
            <Text
              key={v}
              onPress={() => setView(v)}
              style={[styles.toggle, view === v && styles.toggleActive]}
              accessibilityRole="button"
            >
              {v === "card" ? "Card" : "Table"}
            </Text>
          ))}
        </View>
      </View>

      {!!actionError && !selected && (
        <View style={styles.notice}>
          <Text style={styles.errorText}>{actionError}</Text>
          <Text
            style={styles.linkText}
            onPress={() => dispatch(clearActionError())}
          >
            Dismiss
          </Text>
        </View>
      )}

      <View style={styles.section}>
        <StrategyBuilder
          onRunBacktest={(id) =>
            navigation.navigate("Backtest", { strategyId: id })
          }
        />
        {items.length === 0 ? (
          <Text style={styles.emptyText}>No strategies yet.</Text>
        ) : view === "table" ? (
          <View style={styles.tableWrap}>
            <StrategyTable strategies={items} styles={styles} theme={theme} />
          </View>
        ) : (
          items.map((s) => (
            <StrategyCard
              key={s.id}
              strategy={s}
              curveEntry={curves[s.id]}
              busy={busyId === s.id}
              onView={(st) => setSelectedId(st.id)}
              onToggle={handleToggle}
              onBacktest={handleBacktest}
              styles={styles}
              theme={theme}
            />
          ))
        )}
      </View>

      <View style={styles.sectionAlt}>
        <Text style={styles.sectionTitle}>
          Reference backtests on real prices
        </Text>
        <Text style={styles.sectionSub}>
          Measured results of the momentum and mean-reversion rules on{" "}
          {BACKTEST_INSTRUMENT} daily closes, {BACKTEST_PERIOD}, with the
          buy-and-hold benchmark, for comparison with your strategies above.
          Past results do not predict future returns.
        </Text>
        <View style={styles.refTable}>
          {BACKTEST_RESULTS.map((r, i) => (
            <View
              key={r.strategy}
              style={[styles.refRow, i === 0 && styles.refRowFirst]}
            >
              <Text style={styles.refName}>{r.strategy}</Text>
              <Text style={styles.refMeta}>
                {pctRet(r.totalReturn, true)} return · Sharpe{" "}
                {r.sharpeRatio.toFixed(2)} · max DD -{pctRet(r.maxDrawdown)} ·{" "}
                {r.completedTrades} trips
              </Text>
            </View>
          ))}
        </View>
      </View>

      {selected && (
        <StrategyDetail
          strategy={selected}
          curveEntry={curves[selected.id]}
          busy={busyId === selected.id}
          actionError={actionError}
          onClose={() => {
            dispatch(clearActionError());
            setSelectedId(null);
          }}
          onSave={handleSave}
          styles={styles}
          theme={theme}
        />
      )}
    </ScrollView>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    actionRow: { flexDirection: "row", gap: 10, marginTop: 14 },
    bigChart: { marginTop: 16 },
    card: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      marginBottom: 12,
      padding: 16,
    },
    runLabel: { marginTop: 8 },
    tabScroll: {
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      flexGrow: 0,
    },
    cardDesc: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      lineHeight: 17,
      marginTop: 6,
    },
    cardTitle: {
      color: theme.colors.onSurface,
      fontSize: 16,
      fontWeight: "700",
    },
    cardTop: { alignItems: "flex-start", flexDirection: "row", gap: 8 },
    cardType: {
      color: theme.colors.onSurfaceFaint,
      fontSize: 12,
      marginTop: 2,
    },
    container: { backgroundColor: theme.colors.background, flexGrow: 1 },
    emptyText: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      paddingVertical: 24,
      textAlign: "center",
    },
    errorText: { color: theme.colors.error, fontSize: 13, marginTop: 8 },
    flex: { flex: 1 },
    hero: {
      backgroundColor: theme.colors.surface,
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      paddingBottom: 18,
      paddingHorizontal: 16,
      paddingTop: 20,
    },
    hintCenter: {
      color: theme.colors.onSurfaceFaint,
      fontSize: 11,
      marginBottom: 6,
      textAlign: "center",
    },
    legend: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 11,
      marginTop: 8,
      textAlign: "center",
    },
    linkText: { color: theme.colors.primary, fontSize: 12, fontWeight: "700" },
    metricBox: {
      backgroundColor: theme.colors.surfaceVariant,
      borderRadius: 8,
      flex: 1,
      padding: 8,
    },
    metricLabel: { color: theme.colors.onSurfaceFaint, fontSize: 11 },
    metricRow: { flexDirection: "row", gap: 6, marginTop: 4 },
    metricValue: {
      color: theme.colors.onSurface,
      fontSize: 13,
      fontVariant: ["tabular-nums"],
      fontWeight: "700",
      marginTop: 2,
    },
    miniChart: { marginVertical: 12 },
    modal: {
      backgroundColor: theme.colors.background,
      flex: 1,
      paddingTop: 48,
    },
    modalBody: { padding: 16, paddingBottom: 40 },
    modalHeader: {
      alignItems: "flex-start",
      flexDirection: "row",
      gap: 8,
      paddingHorizontal: 16,
      paddingBottom: 12,
    },
    modalTitle: {
      color: theme.colors.onBackground,
      fontSize: 20,
      fontWeight: "800",
    },
    noCurve: {
      alignItems: "center",
      borderColor: theme.colors.outlineVariant,
      borderRadius: 8,
      borderStyle: "dashed",
      borderWidth: 1,
      gap: 6,
      height: 90,
      justifyContent: "center",
    },
    noCurveText: { color: theme.colors.onSurfaceVariant, fontSize: 12 },
    noteText: {
      color: theme.colors.onSurfaceFaint,
      fontSize: 11,
      lineHeight: 15,
      marginTop: 8,
    },
    notice: {
      alignItems: "center",
      backgroundColor: theme.colors.surfaceVariant,
      borderRadius: 10,
      flexDirection: "row",
      gap: 12,
      justifyContent: "space-between",
      marginHorizontal: 16,
      marginTop: 12,
      padding: 12,
    },
    okText: { color: theme.colors.success, fontSize: 13, marginTop: 8 },
    outlineBtn: { borderColor: theme.colors.outline },
    paramInput: {
      backgroundColor: theme.colors.surface,
      minWidth: 130,
      textAlign: "right",
    },
    paramKey: {
      color: theme.colors.onSurfaceVariant,
      flex: 1,
      fontFamily: "monospace",
      fontSize: 13,
    },
    paramRow: {
      alignItems: "center",
      backgroundColor: theme.colors.surfaceVariant,
      borderRadius: 8,
      flexDirection: "row",
      gap: 10,
      marginTop: 10,
      paddingHorizontal: 12,
      paddingVertical: 8,
    },
    refMeta: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      lineHeight: 17,
      marginTop: 2,
    },
    refName: { color: theme.colors.onSurface, fontSize: 14, fontWeight: "700" },
    refRow: {
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      paddingVertical: 12,
    },
    refRowFirst: { borderTopWidth: 0 },
    refTable: {
      backgroundColor: theme.colors.background,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      paddingHorizontal: 14,
    },
    section: { paddingHorizontal: 16, paddingTop: 16 },
    sectionAlt: {
      backgroundColor: theme.colors.surface,
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      marginTop: 12,
      padding: 16,
    },
    sectionLabel: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      lineHeight: 17,
    },
    sectionSub: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      lineHeight: 19,
      marginBottom: 12,
      marginTop: 4,
    },
    sectionTitle: {
      color: theme.colors.onBackground,
      fontSize: 18,
      fontWeight: "700",
    },
    skeleton: { backgroundColor: theme.colors.surfaceVariant, borderWidth: 0 },
    statusPill: {
      borderRadius: 999,
      fontSize: 11,
      fontWeight: "700",
      overflow: "hidden",
      paddingHorizontal: 10,
      paddingVertical: 3,
    },
    subtitle: { color: theme.colors.onSurfaceVariant, fontSize: 14 },
    tab: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      fontWeight: "600",
      paddingVertical: 10,
    },
    tabActive: {
      borderBottomColor: theme.colors.primary,
      borderBottomWidth: 2,
      color: theme.colors.primary,
    },
    tabRow: {
      flexDirection: "row",
      gap: 20,
      paddingHorizontal: 16,
    },
    table: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      overflow: "hidden",
    },
    tableHeader: {
      backgroundColor: theme.colors.surfaceVariant,
      flexDirection: "row",
      paddingHorizontal: 12,
      paddingVertical: 10,
    },
    tableRow: {
      alignItems: "center",
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      flexDirection: "row",
      paddingHorizontal: 12,
      paddingVertical: 12,
    },
    tableWrap: { marginBottom: 12 },
    tcName: { width: 150 },
    tcNum: { width: 72 },
    td: { color: theme.colors.onSurfaceVariant, fontSize: 13 },
    tdName: { color: theme.colors.onSurface, fontSize: 13, fontWeight: "600" },
    th: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 11,
      fontWeight: "700",
    },
    title: {
      color: theme.colors.onBackground,
      fontSize: 28,
      fontWeight: "800",
      letterSpacing: -0.5,
      marginBottom: 4,
    },
    toggle: {
      borderColor: theme.colors.outlineVariant,
      borderRadius: 8,
      borderWidth: 1,
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      fontWeight: "600",
      overflow: "hidden",
      paddingHorizontal: 14,
      paddingVertical: 6,
    },
    toggleActive: {
      backgroundColor: theme.colors.primary,
      borderColor: theme.colors.primary,
      color: "#ffffff",
    },
    toggleRow: { flexDirection: "row", gap: 8, marginTop: 14 },
  });
