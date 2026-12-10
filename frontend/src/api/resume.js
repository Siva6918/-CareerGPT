import apiClient from "./client";

export async function analyzeResume(formData) {
  const { data } = await apiClient.post("/api/resume/analyze", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}
