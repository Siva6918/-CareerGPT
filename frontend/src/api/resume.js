import apiClient from "./client";

export async function fetchHealth() {
  const { data } = await apiClient.get("/api/health");
  return data;
}

export async function analyzeResume(payload) {
  if (payload instanceof FormData) {
    const { data } = await apiClient.post("/api/resume/analyze", payload, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 75000,
    });
    return data;
  }
  const { data } = await apiClient.post("/api/resume/analyze", payload, { timeout: 45000 });
  return data;
}

export async function listResumes() {
  const { data } = await apiClient.get("/api/resume/list");
  return data.resumes || [];
}

export async function deleteResume(resumeId) {
  const { data } = await apiClient.delete(`/api/resume/${resumeId}`);
  return data;
}

export async function getResumeAnalysis(analysisId) {
  const { data } = await apiClient.get(`/api/resume/analysis/${analysisId}`);
  return data;
}

export async function getResumeHistory() {
  const { data } = await apiClient.get("/api/resume/history");
  return data.history || [];
}

export async function applyResumeSkills(resumeId, skills) {
  const { data } = await apiClient.post(`/api/resume/${resumeId}/apply-skills`, { skills });
  return data;
}

export async function downloadResumeFile(resumeId, filename = "resume.pdf") {
  const response = await apiClient.get(`/api/resume/${resumeId}/file`, { responseType: "blob" });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}
