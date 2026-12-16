/**
 * Infrared TV Remote & Keyboard input binder (includes MIX, POWER, Fastext, Hold, Reveal).
 */

export type RemoteAction =
  | { type: "digit"; digit: string }
  | { type: "fastext"; slot: 0 | 1 | 2 | 3 }
  | { type: "index" }
  | { type: "tribute" }
  | { type: "hold" }
  | { type: "reveal" }
  | { type: "mix" }
  | { type: "power" }
  | { type: "page-next" }
  | { type: "page-prev" }
  | { type: "sub-next" }
  | { type: "sub-prev" }
  | { type: "music" }
  | { type: "sfx" };

export function bindRemoteControls(
  root: Document,
  onAction: (action: RemoteAction) => void,
): void {
  root.addEventListener("click", (ev) => {
    const target = (ev.target as HTMLElement | null)?.closest("button");
    if (!target) {
      return;
    }
    const digit = target.dataset.digit;
    if (digit !== undefined) {
      onAction({ type: "digit", digit });
      return;
    }
    const act = target.dataset.action;
    if (!act) {
      return;
    }
    switch (act) {
      case "fastext-0":
        onAction({ type: "fastext", slot: 0 });
        break;
      case "fastext-1":
        onAction({ type: "fastext", slot: 1 });
        break;
      case "fastext-2":
        onAction({ type: "fastext", slot: 2 });
        break;
      case "fastext-3":
        onAction({ type: "fastext", slot: 3 });
        break;
      case "index":
        onAction({ type: "index" });
        break;
      case "tribute":
        onAction({ type: "tribute" });
        break;
      case "hold":
        onAction({ type: "hold" });
        break;
      case "reveal":
        onAction({ type: "reveal" });
        break;
      case "mix":
        onAction({ type: "mix" });
        break;
      case "power":
        onAction({ type: "power" });
        break;
      case "page-next":
        onAction({ type: "page-next" });
        break;
      case "page-prev":
        onAction({ type: "page-prev" });
        break;
      case "sub-next":
        onAction({ type: "sub-next" });
        break;
      case "sub-prev":
        onAction({ type: "sub-prev" });
        break;
      case "music":
        onAction({ type: "music" });
        break;
      case "sfx":
        onAction({ type: "sfx" });
        break;
    }
  });

  window.addEventListener("keydown", (ev) => {
    const activeEl = document.activeElement;
    if (
      activeEl &&
      (activeEl.tagName === "INPUT" ||
        activeEl.tagName === "TEXTAREA" ||
        (activeEl as HTMLElement).isContentEditable)
    ) {
      return;
    }
    if (document.querySelector("dialog[open]")) {
      return;
    }
    if (ev.metaKey || ev.ctrlKey || ev.altKey) {
      return;
    }

    if (/^[0-9]$/.test(ev.key)) {
      ev.preventDefault();
      onAction({ type: "digit", digit: ev.key });
      return;
    }

    switch (ev.key.toLowerCase()) {
      case "r":
        ev.preventDefault();
        onAction({ type: "fastext", slot: 0 });
        break;
      case "g":
        ev.preventDefault();
        onAction({ type: "fastext", slot: 1 });
        break;
      case "y":
        ev.preventDefault();
        onAction({ type: "fastext", slot: 2 });
        break;
      case "b":
      case "c":
        ev.preventDefault();
        onAction({ type: "fastext", slot: 3 });
        break;
      case "h":
        ev.preventDefault();
        onAction({ type: "hold" });
        break;
      case "v":
      case "?":
        ev.preventDefault();
        onAction({ type: "reveal" });
        break;
      case "x":
        ev.preventDefault();
        onAction({ type: "mix" });
        break;
      case "p":
        ev.preventDefault();
        onAction({ type: "power" });
        break;
      case "i":
      case "home":
        ev.preventDefault();
        onAction({ type: "index" });
        break;
      case "arrowup":
        ev.preventDefault();
        onAction({ type: "page-next" });
        break;
      case "arrowdown":
        ev.preventDefault();
        onAction({ type: "page-prev" });
        break;
      case "arrowright":
      case "]":
        ev.preventDefault();
        onAction({ type: "sub-next" });
        break;
      case "arrowleft":
      case "[":
        ev.preventDefault();
        onAction({ type: "sub-prev" });
        break;
      case "m":
        ev.preventDefault();
        onAction({ type: "music" });
        break;
    }
  });
}
