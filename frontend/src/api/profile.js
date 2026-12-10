import apiClient from "./client";

export async function fetchFullPortfolio() {
  const { data } = await apiClient.get("/api/profile/full");
  return data;
}

export async function updatePortfolioSection(section, dataPayload) {
  const { data } = await apiClient.put(`/api/profile/sections/${section}`, {
    data: dataPayload,
  });
  return data;
}

export async function uploadProfileAsset(file, kind) {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("kind", kind);
  const { data } = await apiClient.post("/api/profile/upload", fd, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function connectCodingPlatform(platform, username) {
  const { data } = await apiClient.post("/api/profile/coding/connect", {
    platform,
    username,
  });
  return data;
}

export async function syncCodingPlatform(platform) {
  const { data } = await apiClient.post("/api/profile/coding/sync", { platform });
  return data;
}

export async function updatePortfolioVisibility(payload) {
  const { data } = await apiClient.put("/api/profile/visibility", payload);
  return data;
}

export async function fetchPublicPortfolio(username) {
  const { data } = await apiClient.get(`/api/public/${encodeURIComponent(username)}`);
  return data;
}

export async function seedSamplePortfolio() {
  const { data } = await apiClient.post("/api/dev/seed-profile", {});
  return data;
}
