import { API_ENDPOINTS } from "../constants/config";
import api from "./api";

// Strategies API: the same endpoints the web Strategies page uses
// (web-frontend/src/services/api.ts).
export const strategyService = {
  getStrategies: async () => {
    const response = await api.get(API_ENDPOINTS.STRATEGIES.LIST);
    return response.data;
  },

  // { strategyId, equityCurve: [{ day, value, benchmark }], basis }
  getEquityCurve: async (id) => {
    const response = await api.get(API_ENDPOINTS.STRATEGIES.EQUITY_CURVE(id));
    return response.data;
  },

  // Save a private strategy: { name, type, description, parameters }.
  create: async (strategy) => {
    const response = await api.post(API_ENDPOINTS.STRATEGIES.CREATE, strategy);
    return response.data;
  },

  // Completed backtest runs stored on the strategy (newest first).
  getRunHistory: async (id) => {
    const response = await api.get(API_ENDPOINTS.STRATEGIES.BACKTESTS(id));
    return response.data;
  },

  activate: async (id) => {
    const response = await api.post(API_ENDPOINTS.STRATEGIES.ACTIVATE(id));
    return response.data;
  },

  deactivate: async (id) => {
    const response = await api.post(API_ENDPOINTS.STRATEGIES.DEACTIVATE(id));
    return response.data;
  },

  // Partial update, e.g. { parameters: { lookback: 30 } }.
  update: async (id, patch) => {
    const response = await api.patch(
      API_ENDPOINTS.STRATEGIES.UPDATE(id),
      patch,
    );
    return response.data;
  },
};

export default strategyService;
