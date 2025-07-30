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

