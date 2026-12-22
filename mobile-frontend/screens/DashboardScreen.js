import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, View } from "react-native";
import { Button, Text, useTheme } from "react-native-paper";
import { useDispatch, useSelector } from "react-redux";
import DataSourceBadge from "../components/DataSourceBadge";
import EquityChart from "../components/EquityChart";
import KPICard from "../components/KPICard";
import LoadingSpinner from "../components/LoadingSpinner";
import {
  closePosition,
  fetchPerformance,
  fetchPortfolio,
  fetchPositions,
} from "../store/slices/portfolioSlice";
import { confirmAction } from "../utils/confirm";
import { formatCurrency, formatSignedCurrency } from "../utils/format";

// Trading dashboard (the signed-in landing tab). Mirrors the web Dashboard
// page: welcome header with the data source, four KPI cards, the 30-day
// equity curve and the open positions with a Close action.

const pctText = (n) => `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`;

export default function DashboardScreen() {
  const theme = useTheme();
  const dispatch = useDispatch();

  const portfolioState = useSelector((state) => state.portfolio) ?? {};
  const {
    data = null,
    loading = false,
    error = null,
    positions = [],
    performanceByTimeframe = {},
    closingId = null,
  } = portfolioState;
  const { user } = useSelector((state) => state.auth);
  const [refreshing, setRefreshing] = useState(false);

  const loadAll = useCallback(
    () =>
      Promise.all([
        dispatch(fetchPortfolio()),
        dispatch(fetchPositions()),
        dispatch(fetchPerformance("1M")),
      ]),
    [dispatch],
  );

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    await loadAll();
    setRefreshing(false);
  }, [loadAll]);

  const handleClose = (position) =>
    confirmAction({
      title: "Close position",
      message: `Close your ${position.ticker} position?`,
      confirmLabel: "Close",
      onConfirm: () => dispatch(closePosition(position.id)),
    });

  const performance = performanceByTimeframe["1M"];
  const equityValues = useMemo(() => {
    const curve = Array.isArray(performance?.equityCurve)
      ? performance.equityCurve
      : [];
    return curve.map((p) => Number(p.value)).filter(Number.isFinite);
  }, [performance]);

  const kpiData = useMemo(() => {
    const zero = "$0.00";
    if (!data) {
      return [
        {
          title: "Total Value",
          value: zero,
          change: "",
          changeColor: theme.colors.onSurfaceVariant,
          icon: "chart-line",
        },
        {
          title: "Daily P&L",
          value: `+${zero}`,
          change: "0.0%",
          changeColor: theme.colors.onSurfaceVariant,
          icon: "trending-up",
        },
        {
          title: "Total P&L",
          value: `+${zero}`,
          change: "0.0%",
          changeColor: theme.colors.onSurfaceVariant,
          icon: "chart-bell-curve-cumulative",
        },
        {
          title: "Cash",
          value: zero,
          change: "",
          changeColor: theme.colors.primary,
          icon: "cash",
        },
      ];
    }

    // The backend portfolio response returns totalValue/cash/dailyPnL/totalPnL.
    // Older shapes used `value`; fall back so both contracts render correctly.
    const totalValue = data.totalValue ?? data.value ?? 0;
    const cash = data.cash ?? 0;
    // null means today's change is not known (no previous close): show N/A.
    const dailyKnown = data.dailyPnL != null;
    const dailyPnLNum = data.dailyPnL ?? 0;
    const totalPnLNum = data.totalPnL ?? 0;

    // Daily percent: derive from the prior-day base when not supplied.
    const priorBase = totalValue - dailyPnLNum;
    const dailyPnLPercent =
      data.dailyPnLPercent ?? (priorBase ? (dailyPnLNum / priorBase) * 100 : 0);
    const totalPnLPercent = totalValue
      ? (totalPnLNum / (totalValue - totalPnLNum || 1)) * 100
      : 0;

    const dailyColor =
      dailyPnLNum >= 0 ? theme.colors.success : theme.colors.error;
    const totalColor =
      totalPnLNum >= 0 ? theme.colors.success : theme.colors.error;

    return [
      {
        title: "Total Value",
        value: formatCurrency(totalValue),
        change: dailyKnown ? pctText(dailyPnLPercent) : "N/A",
        changeColor: dailyColor,
        icon: "chart-line",
      },
      {
        title: "Daily P&L",
        value: dailyKnown ? formatSignedCurrency(dailyPnLNum) : "N/A",
        change: dailyKnown ? pctText(dailyPnLPercent) : "",
        changeColor: dailyColor,
        icon: "trending-up",
      },
      {
        title: "Total P&L",
        value: formatSignedCurrency(totalPnLNum),
        change: pctText(totalPnLPercent),
        changeColor: totalColor,
        icon: "chart-bell-curve-cumulative",
      },
      {
        title: "Cash",
        value: formatCurrency(cash),
        change: "",
        changeColor: theme.colors.primary,
        icon: "cash",
      },
    ];
  }, [data, theme.colors]);

  const styles = useMemo(() => createStyles(theme), [theme]);

  if (loading && !data)
    return <LoadingSpinner message="Loading portfolio..." />;

  const openPositions = Array.isArray(positions) ? positions : [];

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
      {error && !data && (
        <View style={styles.notice}>
          <Text style={styles.noticeText}>
            Live data is unavailable right now, so placeholder values are shown.
            Pull down to retry.
          </Text>
        </View>
      )}

      <View style={styles.heroSection}>
        {user && (
          <Text style={styles.greetingText}>
            Welcome back
            {user.name ? `, ${user.name.split(" ")[0]}` : ""}
          </Text>
        )}
        <Text style={styles.titleText}>
          Trading <Text style={styles.titleAccent}>Dashboard</Text>
        </Text>
        <Text style={styles.subtitleText}>
          Paper portfolio at delayed market prices
        </Text>
        <DataSourceBadge style={styles.badge} />
      </View>

      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Portfolio Overview</Text>
        <View style={styles.kpiContainer}>
          {kpiData.map((kpi) => (
            <KPICard key={kpi.title} {...kpi} isLoading={loading && !data} />
          ))}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.card}>
          <View style={styles.cardHeader}>
            <View style={styles.flex}>
              <Text style={styles.cardTitle}>Equity curve</Text>
              <Text style={styles.cardSub}>
                Current holdings valued at the last 30 days of closes
              </Text>
            </View>
            <Text style={styles.pill}>30D</Text>
          </View>
          {equityValues.length > 1 ? (
            <EquityChart
              values={equityValues}
              height={170}
              showRange
              formatValue={(v) => `$${(v / 1000).toFixed(1)}k`}
              accessibilityLabel="Portfolio equity curve, last 30 days"
            />
          ) : (
            <View style={styles.empty}>
              <Text style={styles.emptyTitle}>No performance data yet</Text>
              <Text style={styles.emptyHint}>
                Equity history appears once trades settle.
              </Text>
            </View>
          )}
        </View>
      </View>

      <View style={styles.section}>
        <View style={styles.card}>
          <Text style={styles.cardTitle}>
            Open positions{" "}
            <Text style={styles.count}>({openPositions.length})</Text>
          </Text>
          {openPositions.length === 0 ? (
            <View style={styles.empty}>
              <Text style={styles.emptyTitle}>No open positions</Text>
              <Text style={styles.emptyHint}>
                Activate a strategy to start trading.
              </Text>
            </View>
          ) : (
            openPositions.map((pos, i) => {
              const pnl = Number(pos.unrealizedPnL ?? 0);
              return (
                <View
                  key={pos.id ?? `${pos.ticker}-${i}`}
                  style={[styles.posRow, i === 0 && styles.posRowFirst]}
                >
                  <View style={styles.posMain}>
                    <Text style={styles.posTicker}>{pos.ticker}</Text>
                    <Text style={styles.posMeta}>
                      {pos.quantity} @ {formatCurrency(pos.entryPrice)} · now{" "}
                      {formatCurrency(pos.currentPrice)}
                    </Text>
                  </View>
                  <View style={styles.posRight}>
                    <Text
                      style={[
                        styles.posPnl,
                        {
                          color:
                            pnl >= 0
                              ? theme.colors.success
                              : theme.colors.error,
                        },
                      ]}
                    >
                      {formatSignedCurrency(pnl)}
                    </Text>
                    <Button
                      compact
                      mode="text"
                      textColor={theme.colors.error}
                      disabled={closingId === pos.id}
                      onPress={() => handleClose(pos)}
                    >
                      Close
                    </Button>
                  </View>
                </View>
              );
            })
          )}
        </View>
      </View>
    </ScrollView>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    badge: { marginTop: 12 },
    card: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      padding: 16,
    },
    cardHeader: {
      alignItems: "flex-start",
      flexDirection: "row",
      gap: 12,
      marginBottom: 12,
    },
    cardSub: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      marginTop: 2,
    },
    cardTitle: {
      color: theme.colors.onSurface,
      fontSize: 16,
      fontWeight: "700",
    },
    container: { backgroundColor: theme.colors.background, flexGrow: 1 },
    count: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      fontWeight: "500",
    },
    empty: { alignItems: "center", paddingVertical: 28 },
    emptyHint: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      marginTop: 4,
    },
    emptyTitle: {
      color: theme.colors.onSurface,
      fontSize: 14,
      fontWeight: "600",
    },
    flex: { flex: 1 },
    greetingText: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      marginBottom: 4,
    },
    heroSection: {
      backgroundColor: theme.colors.surface,
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      paddingBottom: 20,
      paddingHorizontal: 16,
      paddingTop: 20,
    },
    kpiContainer: {
      flexDirection: "row",
      flexWrap: "wrap",
      justifyContent: "space-between",
      marginTop: 12,
    },
    notice: {
      backgroundColor: theme.colors.surfaceVariant,
      borderRadius: 10,
      marginHorizontal: 16,
      marginTop: 12,
      padding: 12,
    },
    noticeText: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      lineHeight: 17,
    },
    pill: {
      backgroundColor: theme.colors.primaryLight,
      borderRadius: 999,
      color: theme.colors.primary,
      fontSize: 11,
      fontWeight: "700",
      overflow: "hidden",
      paddingHorizontal: 10,
      paddingVertical: 3,
    },
    posMain: { flex: 1 },
    posMeta: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      marginTop: 2,
    },
    posPnl: { fontSize: 14, fontVariant: ["tabular-nums"], fontWeight: "700" },
    posRight: { alignItems: "flex-end" },
    posRow: {
      alignItems: "center",
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      flexDirection: "row",
      gap: 12,
      paddingVertical: 12,
    },
    posRowFirst: { marginTop: 12 },
    posTicker: {
      color: theme.colors.onSurface,
      fontSize: 15,
      fontWeight: "700",
    },
    section: { paddingHorizontal: 16, paddingTop: 20 },
    sectionTitle: {
      color: theme.colors.onBackground,
      fontSize: 20,
      fontWeight: "700",
    },
    subtitleText: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
      lineHeight: 20,
    },
    titleAccent: { color: theme.colors.primary },
    titleText: {
      color: theme.colors.onBackground,
      fontSize: 28,
      fontWeight: "800",
      letterSpacing: -0.5,
      marginBottom: 4,
    },
  });
