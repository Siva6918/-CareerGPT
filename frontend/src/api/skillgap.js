import apiClient from "./client";

export async function analyzeSkillGap(payload) {
  const { data } = await apiClient.post("/api/skillgap/analyze", payload);
  return data;
}
