import { fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { expect, test, vi } from "vitest";
import { apiService } from "../services/api";
import { Trading } from "./Trading";

test("displays the paper desk's refusal and keeps the ticket editable", async () => {
  const orders = vi.spyOn(apiService, "getOrders").mockResolvedValue([]);
  const create = vi
    .spyOn(apiService, "createOrder")
    .mockRejectedValue({ message: "Not enough cash" });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Trading />
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByPlaceholderText("AAPL"), {
    target: { value: "MSFT" },
  });
  fireEvent.change(screen.getByPlaceholderText("100"), {
    target: { value: "500" },
  });
  fireEvent.click(screen.getByText("Submit buy order"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Not enough cash");
  expect(screen.getByPlaceholderText("AAPL")).toHaveValue("MSFT");
  create.mockRestore();
  orders.mockRestore();
});
