import apiClient from "./client";

export async function analyzeSkillGap(payload = {}) {
  const { data } = await apiClient.post("/api/skillgap/analyze", payload);
  return data;
}

export async function getLatestSkillGap() {
  const { data } = await apiClient.get("/api/skillgap/latest");
  return data;
}

export async function toggleRoadmapTask(roadmapId, taskId, done) {
  const { data } = await apiClient.patch(
    `/api/skillgap/roadmap/${encodeURIComponent(roadmapId)}/tasks/${encodeURIComponent(taskId)}`,
    { done }
  );
  return data;
}

export async function markSkillLearned(skill) {
  const { data } = await apiClient.post("/api/skillgap/skills/learned", { skill });
  return data;
}

export async function regenerateRoadmap(roadmapId, payload) {
  const { data } = await apiClient.post(
    `/api/skillgap/roadmap/${encodeURIComponent(roadmapId)}/regenerate`,
    payload
  );
  return data;
}
