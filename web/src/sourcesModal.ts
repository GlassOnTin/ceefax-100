/**
 * Builds and controls the accessible Information Sources & Attribution dialog
 * opened from the discrete footer link at the bottom of the page.
 */

import { SOURCE_GROUPS, type SourceCategoryKind, type SourceGroup } from "./sourcesCatalog";

export interface SourcesDialogBindings {
  dialog: HTMLDialogElement;
  body: HTMLElement;
  openButton: HTMLButtonElement;
  closeButton: HTMLButtonElement;
  onJumpToPage: (pageCode: string) => void;
}

const KIND_CLASS: Record<SourceCategoryKind, string> = {
  live: "src-badge-live",
  ai: "src-badge-ai",
  editorial: "src-badge-editorial",
  credits: "src-badge-credits",
};

function appendGroup(
  container: HTMLElement,
  group: SourceGroup,
  onSelectPage: (pageCode: string) => void,
): void {
  const section = document.createElement("section");
  section.className = "sources-group";

  const heading = document.createElement("h3");
  heading.className = "sources-group-title";
  heading.textContent = group.title;
  section.appendChild(heading);

  const sub = document.createElement("p");
  sub.className = "sources-group-sub";
  sub.textContent = group.subtitle;
  section.appendChild(sub);

  const list = document.createElement("div");
  list.className = "sources-entry-list";

  for (const entry of group.entries) {
    const card = document.createElement("article");
    card.className = "source-card";

    const topRow = document.createElement("div");
    topRow.className = "source-card-top";

    const title = document.createElement("h4");
    title.className = "source-card-name";
    title.textContent = entry.name;
    topRow.appendChild(title);

    const badge = document.createElement("span");
    badge.className = `source-badge ${KIND_CLASS[group.kind]}`;
    badge.textContent = entry.badge;
    topRow.appendChild(badge);
    card.appendChild(topRow);

    const rangeEl = document.createElement("div");
    rangeEl.className = "source-card-pages";
    rangeEl.textContent = `Pages: ${entry.pageRange}`;
    card.appendChild(rangeEl);

    const summaryEl = document.createElement("p");
    summaryEl.className = "source-card-summary";
    summaryEl.textContent = entry.summary;
    card.appendChild(summaryEl);

    const footerRow = document.createElement("div");
    footerRow.className = "source-card-links";

    for (const link of entry.links) {
      const a = document.createElement("a");
      a.className = "source-ext-link";
      a.href = link.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = link.label;
      footerRow.appendChild(a);
    }

    for (const pg of entry.quickJumpPages) {
      const jumpBtn = document.createElement("button");
      jumpBtn.type = "button";
      jumpBtn.className = "source-page-pill";
      jumpBtn.dataset.sourcePage = pg;
      jumpBtn.textContent = `P${pg}`;
      jumpBtn.title = `Open Ceefax page ${pg}`;
      jumpBtn.addEventListener("click", () => onSelectPage(pg));
      footerRow.appendChild(jumpBtn);
    }

    card.appendChild(footerRow);
    list.appendChild(card);
  }

  section.appendChild(list);
  container.appendChild(section);
}

export function bindSourcesDialog(opts: SourcesDialogBindings): void {
  const { dialog, body, openButton, closeButton, onJumpToPage } = opts;

  const closeModal = (): void => {
    if (dialog.open) {
      dialog.close();
    }
    openButton.focus();
  };

  const jumpAndClose = (pageCode: string): void => {
    if (dialog.open) {
      dialog.close();
    }
    onJumpToPage(pageCode);
  };

  body.replaceChildren();
  for (const group of SOURCE_GROUPS) {
    appendGroup(body, group, jumpAndClose);
  }

  dialog.querySelectorAll<HTMLButtonElement>("[data-source-page]").forEach((btn) => {
    if (btn.closest("#sources-dialog-body")) return;
    btn.addEventListener("click", () => {
      const pageCode = btn.dataset.sourcePage;
      if (pageCode) {
        jumpAndClose(pageCode);
      }
    });
  });

  openButton.addEventListener("click", () => {
    if (typeof dialog.showModal === "function") {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else {
      dialog.setAttribute("open", "true");
    }
  });

  closeButton.addEventListener("click", closeModal);

  dialog.addEventListener("click", (ev) => {
    if (ev.target === dialog) {
      closeModal();
    }
  });

  dialog.addEventListener("close", () => {
    openButton.focus();
  });
}
