import {
  emitSessionExpired,
  onSessionExpired,
} from "../../services/sessionEvents";

describe("sessionEvents", () => {
  it("tells every listener, and stops after unsubscribe", () => {
    const a = jest.fn();
    const b = jest.fn();
    const offA = onSessionExpired(a);
    onSessionExpired(b);
    emitSessionExpired();
    expect(a).toHaveBeenCalledTimes(1);
    expect(b).toHaveBeenCalledTimes(1);
    offA();
    emitSessionExpired();
    expect(a).toHaveBeenCalledTimes(1);
    expect(b).toHaveBeenCalledTimes(2);
  });
});
