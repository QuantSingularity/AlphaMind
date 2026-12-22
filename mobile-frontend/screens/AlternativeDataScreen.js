import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, View } from "react-native";
import { Icon, Text, useTheme } from "react-native-paper";
import ErrorMessage from "../components/ErrorMessage";
import LoadingSpinner from "../components/LoadingSpinner";
import { researchService } from "../services/researchService";
import { formatNumber, timeAgo } from "../utils/format";

// Alternative data: research modules for satellite, filing and sentiment data
// and what each needs to go live. Mirrors web-frontend/src/pages/AlternativeData.tsx.

const TYPE_LABEL = {
  satellite: "Satellite",
  sentiment: "Sentiment",
  sec: "SEC Filings",
  social: "Social / Transactional",
};

const TYPE_ICON = {
  satellite: "satellite-variant",
  sentiment: "emoticon-outline",
  sec: "file-document-outline",
  social: "account-group-outline",
};

export default function AlternativeDataScreen() {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);

  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isError, setIsError] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const data = await researchService.getAlternativeDataSources();
      setSources(Array.isArray(data) ? data : []);
      setIsError(false);
    } catch {
      setIsError(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }, [load]);

  if (loading) return <LoadingSpinner message="Loading data sources..." />;

  if (isError) {
    return (
      <ErrorMessage
        message="We could not load the alternative data sources."
        onRetry={() => {
          setLoading(true);
          load();
        }}
      />
    );
  }

  const connected = sources.filter((s) => s.status === "active");
  const points = connected.reduce((sum, s) => sum + (s.dataPoints ?? 0), 0);

  const stats = [
    { label: "Connected feeds", value: String(connected.length) },
    { label: "Research modules", value: String(sources.length) },
    {
      label: "Data points",
      value: connected.length ? formatNumber(points) : "N/A",
      hint: connected.length ? null : "No feed connected yet",
    },
  ];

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
        <Text style={styles.eyebrow}>Signals</Text>
        <Text style={styles.title}>Alternative data</Text>
        <Text style={styles.subtitle}>
          Research modules for satellite, filing and sentiment data, and what
          each needs to go live.
        </Text>
      </View>

      <View style={styles.section}>
        <View style={styles.statRow}>
          {stats.map((s) => (
            <View key={s.label} style={styles.statCard}>
              <Text style={styles.statLabel}>{s.label}</Text>
              <Text style={styles.statValue}>{s.value}</Text>
              {!!s.hint && <Text style={styles.statHint}>{s.hint}</Text>}
            </View>
          ))}
        </View>

        {connected.length === 0 && sources.length > 0 && (
          <View style={styles.warnCard}>
            <Text style={styles.warnTitle}>No live feed is connected.</Text>
            <Text style={styles.warnBody}>
              The code for each module is in the repository, but none receives
              data until a provider account and API key are configured. No
              sample or simulated alternative data is shown.
            </Text>
          </View>
        )}

        {sources.length === 0 ? (
          <View style={styles.empty}>
            <Text style={styles.emptyTitle}>No data sources configured</Text>
            <Text style={styles.emptyHint}>
              Alternative-data modules will appear here with their status.
            </Text>
          </View>
        ) : (
          sources.map((source) => {
            const active = source.status === "active";
            return (
              <View key={source.id} style={styles.card}>
                <View style={styles.cardTop}>
                  <View style={styles.iconBox}>
                    <Icon
                      source={TYPE_ICON[source.type] ?? TYPE_ICON.sentiment}
                      size={22}
                      color={theme.colors.primary}
                    />
                  </View>
                  <View style={styles.flex}>
                    <View style={styles.nameRow}>
                      <Text style={styles.cardTitle}>{source.name}</Text>
                      <Text
                        style={[
                          styles.pill,
                          {
                            backgroundColor: active
                              ? `${theme.colors.success}22`
                              : theme.colors.surfaceVariant,
                            color: active
                              ? theme.colors.success
                              : theme.colors.onSurfaceVariant,
                          },
                        ]}
                      >
                        {active ? "Connected" : "Not connected"}
                      </Text>
                    </View>
                    <Text style={styles.typeLabel}>
                      {TYPE_LABEL[source.type] ?? source.type}
                    </Text>
                    {!!source.description && (
                      <Text style={styles.desc}>{source.description}</Text>
                    )}
                  </View>
                </View>

                {(source.requires || source.module || source.lastUpdate) && (
                  <View style={styles.details}>
                    {!!source.requires && (
                      <View style={styles.detailRow}>
                        <Text style={styles.dt}>To go live it needs</Text>
                        <Text style={styles.dd}>{source.requires}</Text>
                      </View>
                    )}
                    {!!source.module && (
                      <View style={styles.detailRow}>
                        <Text style={styles.dt}>Code</Text>
                        <Text style={styles.code}>{source.module}</Text>
                      </View>
                    )}
                    {!!source.lastUpdate && (
                      <View style={styles.detailRow}>
                        <Text style={styles.dt}>Updated</Text>
                        <Text style={styles.dd}>
                          {timeAgo(source.lastUpdate)}
                        </Text>
                      </View>
                    )}
                  </View>
                )}
              </View>
            );
          })
        )}
      </View>
    </ScrollView>
  );
}

const createStyles = (theme) =>
  StyleSheet.create({
    card: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      marginBottom: 12,
      padding: 16,
    },
    cardTitle: {
      color: theme.colors.onSurface,
      flex: 1,
      fontSize: 15,
      fontWeight: "700",
    },
    cardTop: { flexDirection: "row", gap: 12 },
    code: {
      backgroundColor: theme.colors.surfaceVariant,
      borderRadius: 4,
      color: theme.colors.onSurfaceVariant,
      fontFamily: "monospace",
      fontSize: 12,
      marginTop: 2,
      paddingHorizontal: 6,
      paddingVertical: 2,
    },
    container: { backgroundColor: theme.colors.background, flexGrow: 1 },
    dd: { color: theme.colors.onSurface, fontSize: 13, marginTop: 2 },
    desc: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      lineHeight: 19,
      marginTop: 8,
    },
    detailRow: { marginTop: 10 },
    details: {
      borderTopColor: theme.colors.outlineVariant,
      borderTopWidth: 1,
      marginTop: 14,
      paddingTop: 4,
    },
    dt: { color: theme.colors.onSurfaceFaint, fontSize: 12 },
    empty: { alignItems: "center", paddingVertical: 32 },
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
    eyebrow: {
      color: theme.colors.primary,
      fontSize: 12,
      fontWeight: "700",
      letterSpacing: 1,
      marginBottom: 4,
      textTransform: "uppercase",
    },
    flex: { flex: 1 },
    hero: {
      backgroundColor: theme.colors.surface,
      borderBottomColor: theme.colors.outlineVariant,
      borderBottomWidth: 1,
      paddingBottom: 18,
      paddingHorizontal: 16,
      paddingTop: 20,
    },
    iconBox: {
      alignItems: "center",
      backgroundColor: theme.colors.primaryLight,
      borderRadius: 12,
      height: 44,
      justifyContent: "center",
      width: 44,
    },
    nameRow: { alignItems: "flex-start", flexDirection: "row", gap: 8 },
    pill: {
      borderRadius: 999,
      fontSize: 11,
      fontWeight: "700",
      overflow: "hidden",
      paddingHorizontal: 10,
      paddingVertical: 3,
    },
    section: { padding: 16 },
    statCard: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderRadius: 12,
      borderWidth: 1,
      flex: 1,
      padding: 12,
    },
    statHint: {
      color: theme.colors.onSurfaceFaint,
      fontSize: 10,
      marginTop: 2,
    },
    statLabel: { color: theme.colors.onSurfaceVariant, fontSize: 11 },
    statRow: { flexDirection: "row", gap: 8, marginBottom: 12 },
    statValue: {
      color: theme.colors.onSurface,
      fontSize: 20,
      fontVariant: ["tabular-nums"],
      fontWeight: "800",
      marginTop: 4,
    },
    subtitle: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 14,
      lineHeight: 20,
    },
    title: {
      color: theme.colors.onBackground,
      fontSize: 28,
      fontWeight: "800",
      letterSpacing: -0.5,
      marginBottom: 4,
    },
    typeLabel: {
      color: theme.colors.onSurfaceFaint,
      fontSize: 12,
      fontWeight: "600",
      marginTop: 2,
    },
    warnBody: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 13,
      lineHeight: 19,
      marginTop: 4,
    },
    warnCard: {
      backgroundColor: theme.colors.surface,
      borderColor: theme.colors.outlineVariant,
      borderLeftColor: theme.colors.warning,
      borderLeftWidth: 4,
      borderRadius: 12,
      borderWidth: 1,
      marginBottom: 12,
      padding: 16,
    },
    warnTitle: {
      color: theme.colors.onSurface,
      fontSize: 14,
      fontWeight: "700",
    },
  });
