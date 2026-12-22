import AsyncStorage from "@react-native-async-storage/async-storage";
import axios from "axios";
import { API_BASE_URL, API_TIMEOUT, STORAGE_KEYS } from "../constants/config";
import { emitSessionExpired } from "./sessionEvents";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: API_TIMEOUT,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

api.interceptors.request.use(
  async (config) => {
    try {
      const token = await AsyncStorage.getItem(STORAGE_KEYS.AUTH_TOKEN);
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
    } catch (error) {
      console.error("Error retrieving auth token:", error);
    }
    return config;
  },
  (error) => Promise.reject(error),
);

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.code === "ECONNABORTED") {
      return Promise.reject({
        message: "Request timed out - please try again",
        status: 0,
      });
    }

    if (error.response) {
      const { status } = error.response;

      if (status === 401) {
        try {
          await AsyncStorage.multiRemove([
            STORAGE_KEYS.AUTH_TOKEN,
            STORAGE_KEYS.USER_DATA,
          ]);
        } catch (storageError) {
          console.error("Failed to clear auth storage:", storageError);
        }
        // A stored token the server no longer accepts (expired, or its user
        // is gone): sign out so the app returns to Home. A wrong password on
        // the sign-in request itself is a 401 too, but is not a session.
        const url = error.config?.url ?? "";
        if (!url.includes("/api/auth/")) emitSessionExpired();
      }

      return Promise.reject({
        message:
          error.response.data?.message ||
          error.response.data?.error ||
          // FastAPI puts the reason in `detail` (a string for 400/404).
          (typeof error.response.data?.detail === "string"
            ? error.response.data.detail
            : null) ||
          "Server error occurred",
        status,
        data: error.response.data,
      });
    } else if (error.request) {
      return Promise.reject({
        message: "Network error - please check your connection",
        status: 0,
      });
    } else {
      return Promise.reject({
        message: error.message || "An unexpected error occurred",
        status: 0,
      });
    }
  },
);

export default api;
