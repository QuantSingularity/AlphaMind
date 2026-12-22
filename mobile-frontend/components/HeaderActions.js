import { StyleSheet, View } from "react-native";
import { Button, useTheme } from "react-native-paper";
import { useNavigation } from "@react-navigation/native";
import { useSelector } from "react-redux";
import ThemeToggle from "./ThemeToggle";
import UserMenu from "./UserMenu";

// Right-hand side of every navigation header: theme toggle, plus the account
// menu (with Sign out) when signed in or a Sign in button when not.
export default function HeaderActions() {
  const theme = useTheme();
  const navigation = useNavigation();
  const isAuthenticated = useSelector((state) => state.auth.isAuthenticated);

  return (
    <View style={styles.row}>
      <ThemeToggle color={theme.colors.onSurface} />
      {isAuthenticated ? (
        <UserMenu />
      ) : (
        <Button
          compact
          mode="text"
          onPress={() => navigation.navigate("Login")}
          textColor={theme.colors.primary}
        >
          Sign in
        </Button>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { alignItems: "center", flexDirection: "row" },
});
