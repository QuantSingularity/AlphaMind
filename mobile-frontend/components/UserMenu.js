import { useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { Divider, Menu, Text, useTheme } from "react-native-paper";
import { useNavigation } from "@react-navigation/native";
import { useDispatch, useSelector } from "react-redux";
import { logoutUser } from "../store/slices/authSlice";
import { confirmAction } from "../utils/confirm";
import { initialsOf } from "../utils/format";

// Account menu shown in the app header once a user is signed in. Mirrors the
// web header's user menu: Account settings, Home (marketing site) and Sign out.
export default function UserMenu() {
  const theme = useTheme();
  const navigation = useNavigation();
  const dispatch = useDispatch();
  const user = useSelector((state) => state.auth.user);
  const [visible, setVisible] = useState(false);

  const close = () => setVisible(false);
  const go = (route) => {
    close();
    navigation.navigate(route);
  };

  const signOut = () => {
    close();
    confirmAction({
      title: "Sign Out",
      message: "Are you sure you want to sign out?",
      confirmLabel: "Sign Out",
      onConfirm: () => dispatch(logoutUser()),
    });
  };

  return (
    <Menu
      visible={visible}
      onDismiss={close}
      anchorPosition="bottom"
      anchor={
        <Pressable
          onPress={() => setVisible(true)}
          accessibilityRole="button"
          accessibilityLabel="Account menu"
          hitSlop={8}
          style={[styles.avatar, { backgroundColor: theme.colors.primary }]}
        >
          <Text style={styles.avatarText}>
            {initialsOf(user?.name || user?.email)}
          </Text>
        </Pressable>
      }
    >
      <View style={styles.identity}>
        <Text style={[styles.name, { color: theme.colors.onSurface }]}>
          {user?.name || "AlphaMind Trader"}
        </Text>
        {!!user?.email && (
          <Text
            style={[styles.email, { color: theme.colors.onSurfaceVariant }]}
          >
            {user.email}
          </Text>
        )}
      </View>
      <Divider />
      <Menu.Item
        leadingIcon="cog-outline"
        title="Account settings"
        onPress={() => go("Settings")}
      />
      <Menu.Item
        leadingIcon="home-outline"
        title="Home"
        onPress={() => go("Home")}
      />
      <Divider />
      <Menu.Item
        leadingIcon="logout"
        title="Sign out"
        titleStyle={{ color: theme.colors.error }}
        onPress={signOut}
        testID="sign-out-menu-item"
      />
    </Menu>
  );
}

const styles = StyleSheet.create({
  avatar: {
    alignItems: "center",
    borderRadius: 16,
    height: 32,
    justifyContent: "center",
    marginRight: 8,
    width: 32,
  },
  avatarText: { color: "#ffffff", fontSize: 12, fontWeight: "800" },
  email: { fontSize: 12, marginTop: 1 },
  identity: { minWidth: 190, paddingHorizontal: 16, paddingVertical: 10 },
  name: { fontSize: 14, fontWeight: "700" },
});
