import { useState } from "react";
import { StyleSheet, View } from "react-native";
import { Button, Chip, Text, TextInput, useTheme } from "react-native-paper";
import { useDispatch, useSelector } from "react-redux";
import {
  clearCreateError,
  createStrategy,
} from "../store/slices/strategiesSlice";
import {
  buildStrategyPayload,
  DEFAULT_FIELDS,
  RULES,
} from "../utils/strategyBuilder";

// Save a private strategy and test it on historical prices. The mobile twin of
// StrategyBuilder in web-frontend/src/components/StrategyLab.tsx.
export default function StrategyBuilder({ onRunBacktest }) {
  const theme = useTheme();
  const dispatch = useDispatch();
  const styles = createStyles(theme);
  const { creating, createError } = useSelector((state) => state.strategies);

  const [open, setOpen] = useState(false);
  const [rule, setRule] = useState("momentum");
  const [fields, setFields] = useState(DEFAULT_FIELDS);
  const [formError, setFormError] = useState(null);
  const [savedId, setSavedId] = useState(null);

  const set = (key) => (value) => {
    setFields((prev) => ({ ...prev, [key]: value }));
    setFormError(null);
  };

  const toggle = () => {
    setOpen((v) => !v);
    setSavedId(null);
    setFormError(null);
    dispatch(clearCreateError());
  };

  const submit = async () => {
    const { payload, error } = buildStrategyPayload(rule, fields);
    if (error) {
      setFormError(error);
      return;
    }
    setFormError(null);
    const result = await dispatch(createStrategy(payload));
    if (!result.error) {
      setOpen(false);
      setSavedId(result.payload.id);
      setFields(DEFAULT_FIELDS);
    }
  };

  const rl = rule === "rl_agent";
  const message = formError || createError;
  const field = (label, key, extra = {}) => (
    <TextInput
      mode="outlined"
      dense
      label={label}
      accessibilityLabel={label}
      value={fields[key]}
      onChangeText={set(key)}
      style={styles.input}
      autoCapitalize="none"
      {...extra}
    />
  );

  return (
    <View style={styles.card}>
      <View style={styles.header}>
        <View style={styles.flex}>
          <Text style={styles.title}>Strategy builder</Text>
          <Text style={styles.sub}>
            Save a private strategy and test it on historical prices.
          </Text>
        </View>
        <Button
          mode="contained"
          compact
          onPress={toggle}
          accessibilityState={{ expanded: open }}
        >
          {open ? "Close" : "New strategy"}
        </Button>
      </View>

      {!!savedId && (
        <Text style={styles.link} onPress={() => onRunBacktest?.(savedId)}>
          Strategy saved · Run a backtest →
        </Text>
      )}

      {open && (
        <View style={styles.form}>
          {field("Name", "name", {
            placeholder: "Strategy name",
            maxLength: 128,
          })}

          <Text style={styles.label}>Method</Text>
          <View style={styles.chips}>
            {Object.entries(RULES).map(([value, label]) => (
              <Chip
                key={value}
                selected={rule === value}
                showSelectedOverlay
                onPress={() => {
                  setRule(value);
                  setFormError(null);
                }}
              >
                {label}
              </Chip>
            ))}
          </View>

          {rl ? (
            <>
              {field("Seed", "seed", { keyboardType: "number-pad" })}
              {field("Training episodes", "episodes", {
                keyboardType: "number-pad",
              })}
              <Text style={styles.note}>
                60 steps per episode. The final 20% of dates are reserved for
                evaluation.
              </Text>
            </>
          ) : (
            <>
              {field("Ticker", "symbol", { maxLength: 15 })}
              {field("Lookback (trading days)", "lookback", {
                keyboardType: "number-pad",
              })}
              {rule === "momentum" &&
                field("Return threshold (0.02 = 2%)", "threshold", {
                  keyboardType: "decimal-pad",
                })}
              {rule === "mean_reversion" &&
                field("Z-score threshold", "zThreshold", {
                  keyboardType: "decimal-pad",
                })}
              {rule === "trend" && (
                <Text style={styles.note}>
                  Buy after a close above the moving average. Exit after a close
                  at or below it. Orders fill at the next close.
                </Text>
              )}
            </>
          )}

          {!!message && (
            <Text accessibilityRole="alert" style={styles.error}>
              {message}
            </Text>
          )}
          <Button
            mode="contained"
            onPress={submit}
            disabled={creating}
            style={styles.save}
          >
            {creating ? "Saving…" : "Save strategy"}
          </Button>
        </View>
      )}
    </View>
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
    chips: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 12 },
    error: { color: theme.colors.error, fontSize: 13, marginBottom: 8 },
    flex: { flex: 1 },
    form: { marginTop: 14 },
    header: { alignItems: "flex-start", flexDirection: "row", gap: 12 },
    input: { backgroundColor: theme.colors.surface, marginBottom: 10 },
    label: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      fontWeight: "700",
      marginBottom: 8,
    },
    link: {
      color: theme.colors.primary,
      fontSize: 13,
      fontWeight: "700",
      marginTop: 12,
    },
    note: {
      color: theme.colors.onSurfaceVariant,
      fontSize: 12,
      lineHeight: 17,
      marginBottom: 10,
    },
    save: { borderRadius: 8 },
    sub: { color: theme.colors.onSurfaceVariant, fontSize: 12, marginTop: 2 },
    title: { color: theme.colors.onSurface, fontSize: 16, fontWeight: "700" },
  });
