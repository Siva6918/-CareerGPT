import apiClient from "./client";

export async function fetchMentorNext() {
  const { data } = await apiClient.post("/api/mentor/next", {});
  return data;
}
