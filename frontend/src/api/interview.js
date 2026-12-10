import apiClient from "./client";

export async function startInterview(payload) {
  const { data } = await apiClient.post("/api/interview/start", payload);
  return data;
}

export async function submitInterviewAnswer(payload) {
  const { data } = await apiClient.post("/api/interview/answer", payload);
  return data;
}

export async function finishInterview(payload) {
  const { data } = await apiClient.post("/api/interview/finish", payload);
  return data;
}
