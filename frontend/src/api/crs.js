import apiClient from "./client";

export async function fetchCrs() {
  const { data } = await apiClient.get("/api/crs");
  return data;
}
