const el = {
  linkForm: document.getElementById("link-form"),
  targetUrl: document.getElementById("target-url"),
  customCode: document.getElementById("custom-code"),
  linkTitle: document.getElementById("link-title"),
  formFeedback: document.getElementById("form-feedback"),
  totalLinks: document.getElementById("total-links"),
  totalClicks: document.getElementById("total-clicks"),
  linksList: document.getElementById("links-list"),
  refreshBtn: document.getElementById("refresh-btn"),
};

async function apiJson(url, options = {}) {
  const res = await fetch(url, options);
  const data = await res.json();
  if (!res.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d) => d.msg).join(", ")
      : data.detail || "Request failed";
    throw new Error(detail);
  }
  return data;
}

function renderLinks(links) {
  el.linksList.innerHTML = "";
  if (links.length === 0) {
    const p = document.createElement("p");
    p.className = "hint";
    p.textContent = "No short links yet. Create one above!";
    el.linksList.appendChild(p);
    return;
  }

  for (const link of links) {
    const card = document.createElement("article");
    card.className = "link-item";

    const info = document.createElement("div");
    info.className = "link-info";

    const title = document.createElement("div");
    title.className = "link-title";
    title.textContent = link.title || link.code;

    const shortPath = `/s/${link.code}`;
    const fullShortUrl = `${window.location.origin}${shortPath}`;

    const anchor = document.createElement("a");
    anchor.className = "short-url";
    anchor.href = shortPath;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    anchor.textContent = fullShortUrl;
    anchor.addEventListener("click", () => {
      setTimeout(loadLinks, 500);
    });

    const target = document.createElement("p");
    target.className = "target-url";
    target.textContent = `→ ${link.target_url}`;

    info.append(title, anchor, target);

    const actions = document.createElement("div");
    actions.className = "link-actions";

    const clicks = document.createElement("span");
    clicks.className = "click-pill";
    clicks.textContent = `${link.clicks} clicks`;

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "btn btn-secondary";
    copyBtn.textContent = "Copy";
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(fullShortUrl);
        copyBtn.textContent = "Copied!";
        setTimeout(() => {
          copyBtn.textContent = "Copy";
        }, 1200);
      } catch {
        copyBtn.textContent = "Copy failed";
      }
    });

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      await apiJson(`/api/links/${encodeURIComponent(link.code)}`, { method: "DELETE" });
      await loadLinks();
    });

    actions.append(clicks, copyBtn, delBtn);
    card.append(info, actions);
    el.linksList.appendChild(card);
  }
}

async function loadLinks() {
  const data = await apiJson("/api/links");
  el.totalLinks.textContent = String(data.count);
  el.totalClicks.textContent = String(data.total_clicks);
  renderLinks(data.links);
}

el.linkForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  el.formFeedback.textContent = "";
  el.formFeedback.className = "feedback";

  try {
    const created = await apiJson("/api/links", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target_url: el.targetUrl.value,
        custom_code: el.customCode.value || null,
        title: el.linkTitle.value,
      }),
    });
    el.linkForm.reset();
    el.formFeedback.textContent = `Created /s/${created.code}!`;
    el.formFeedback.classList.add("ok");
    await loadLinks();
  } catch (err) {
    el.formFeedback.textContent = err.message;
    el.formFeedback.classList.add("error");
  }
});

el.refreshBtn.addEventListener("click", loadLinks);
window.addEventListener("focus", loadLinks);

loadLinks();
