import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL || ""}/api`;

const pollJob = async (jobId) => {
  for (;;) {
    await new Promise((r) => setTimeout(r, 2500));
    const j = await axios.get(`${API}/jobs/${jobId}`).then((r) => r.data);
    if (j.status === "done") return j.result;
    if (j.status === "error") {
      const err = new Error(j.error);
      err.response = { status: j.code || 500, data: { detail: j.error } };
      throw err;
    }
  }
};

export const buildRoute = async (payload) => {
  const { job_id } = await axios.post(`${API}/routes/build/start`, payload).then((r) => r.data);
  return pollJob(job_id);
};
export const fetchPages = (payload) => axios.post(`${API}/pages`, payload).then((r) => r.data);
export const geocodePlace = (query, region) => axios.post(`${API}/geocode`, { query, region }).then((r) => r.data);
export const revGeocode = (lat, lon) => axios.post(`${API}/revgeocode`, { lat, lon }).then((r) => r.data);
export const roadAt = (lat, lon) => axios.post(`${API}/roadat`, { lat, lon }).then((r) => r.data);
export const projectPoint = (routeId, lat, lon) =>
  axios.post(`${API}/routes/${routeId}/project`, { lat, lon }).then((r) => r.data);
export const exportPdf = (payload) =>
  axios.post(`${API}/export/pdf`, payload, { responseType: "blob" }).then((r) => r.data);
export const exportBatch = (payload) =>
  axios.post(`${API}/export/batch`, payload, { responseType: "blob" }).then((r) => r.data);
export const listProjects = () => axios.get(`${API}/projects`).then((r) => r.data);
export const saveProject = (payload) => axios.post(`${API}/projects`, payload).then((r) => r.data);
export const updateProject = (id, payload) => axios.put(`${API}/projects/${id}`, payload).then((r) => r.data);
export const deleteProject = (id) => axios.delete(`${API}/projects/${id}`).then((r) => r.data);
export const shareProject = (id) => axios.post(`${API}/projects/${id}/share`).then((r) => r.data);
export const revokeShare = (id) => axios.delete(`${API}/projects/${id}/share`).then((r) => r.data);
export const getShared = (token) => axios.get(`${API}/share/${token}`).then((r) => r.data);
export const getSharedPdf = (token) => axios.get(`${API}/share/${token}/pdf`, { responseType: "blob" }).then((r) => r.data);
export const exportProjects = () => axios.get(`${API}/projects/export`, { responseType: "blob" }).then((r) => r.data);
export const importProjects = (payload) => axios.post(`${API}/projects/import`, payload).then((r) => r.data);
export const fetchPlaces = (routeId, group, radiusFt) =>
  axios.post(`${API}/routes/${routeId}/places`, { group, radius_ft: radiusFt }).then((r) => r.data);
export const duplicateProject = (id) => axios.post(`${API}/projects/${id}/duplicate`).then((r) => r.data);
export const buildArea = async (payload) => {
  const { job_id } = await axios.post(`${API}/areas/build/start`, payload).then((r) => r.data);
  return pollJob(job_id);
};
export const getArea = (id) => axios.get(`${API}/areas/${id}`).then((r) => r.data);
export const locateArea = (id, query) => axios.post(`${API}/areas/${id}/locate`, { query }).then((r) => r.data);
export const exportAreaPdf = (payload) =>
  axios.post(`${API}/export/area-pdf`, payload, { responseType: "blob" }).then((r) => r.data);
export const areaPlaces = (id, group) => axios.post(`${API}/areas/${id}/places`, { group }).then((r) => r.data);
export const preloadRegion = (place, radiusMiles, includeElevation) =>
  axios.post(`${API}/regions/preload`, { place, radius_miles: radiusMiles, include_elevation: includeElevation }).then((r) => r.data);
export const listRegions = () => axios.get(`${API}/regions`).then((r) => r.data);
export const deleteRegion = (id) => axios.delete(`${API}/regions/${id}`).then((r) => r.data);
export const pauseRegion = (id) => axios.post(`${API}/regions/${id}/pause`).then((r) => r.data);
export const resumeRegion = (id) => axios.post(`${API}/regions/${id}/resume`).then((r) => r.data);
export const cancelRegion = (id) => axios.post(`${API}/regions/${id}/cancel`).then((r) => r.data);
export const exportRegion = (id) => axios.get(`${API}/regions/${id}/export`, { responseType: "blob" }).then((r) => r.data);
export const importRegion = (payload) => axios.post(`${API}/regions/import`, payload).then((r) => r.data);
export const seedDemo = () => axios.post(`${API}/demo/seed`).then((r) => r.data);
export const listBooks = () => axios.get(`${API}/books`).then((r) => r.data);
export const createBook = (payload) => axios.post(`${API}/books`, payload).then((r) => r.data);
export const getBook = (id) => axios.get(`${API}/books/${id}`).then((r) => r.data);
export const updateBook = (id, payload) => axios.put(`${API}/books/${id}`, payload).then((r) => r.data);
export const deleteBook = (id) => axios.delete(`${API}/books/${id}`).then((r) => r.data);
export const exportBook = (id, mode) =>
  axios.post(`${API}/books/${id}/export`, { mode }, { responseType: "blob" }).then((r) => r.data);
export const captureView = (payload) => axios.post(`${API}/captures`, payload, { timeout: 90000 }).then((r) => r.data);
export const listCaptures = () => axios.get(`${API}/captures`).then((r) => r.data);
export const deleteCapture = (id) => axios.delete(`${API}/captures/${id}`).then((r) => r.data);
export const updateCapture = (id, payload) => axios.patch(`${API}/captures/${id}`, payload).then((r) => r.data);
export const qrPngUrl = (url, color) => `${API}/qr.png?url=${encodeURIComponent(url)}${color ? `&color=${encodeURIComponent(color)}` : ""}`;
export const createTrackLink = (payload) => axios.post(`${API}/track-links`, payload).then((r) => r.data);
export const updateTrackLink = (id, payload) => axios.put(`${API}/track-links/${id}`, payload).then((r) => r.data);
export const listTrackLinks = () => axios.get(`${API}/track-links`).then((r) => r.data);
export const deleteTrackLink = (id) => axios.delete(`${API}/track-links/${id}`).then((r) => r.data);
export const scanUrl = (id) => `${API}/s/${id}`;
export const trackReport = (id) => axios.get(`${API}/track-links/${id}/report`, { params: { scan_url: scanUrl(id) }, responseType: "blob" }).then((r) => r.data);
export const authMe = () => axios.get(`${API}/auth/me`, { withCredentials: true }).then((r) => r.data);
export const authLogin = (p) => axios.post(`${API}/auth/login`, p, { withCredentials: true }).then((r) => r.data);
export const authRegister = (p) => axios.post(`${API}/auth/register`, p, { withCredentials: true }).then((r) => r.data);
export const authLogout = () => axios.post(`${API}/auth/logout`, {}, { withCredentials: true }).then((r) => r.data);
export const authSession = (sid) => axios.post(`${API}/auth/session`, { session_id: sid }, { withCredentials: true }).then((r) => r.data);
export const publishBook = (bid, payload) => axios.post(`${API}/books/${bid}/publish`, payload, { withCredentials: true }).then((r) => r.data);
export const unpublishBook = (bid) => axios.delete(`${API}/books/${bid}/publish`, { withCredentials: true }).then((r) => r.data);
export const publishStatus = (bid) => axios.get(`${API}/books/${bid}/publish-status`, { withCredentials: true }).then((r) => r.data);
export const myGuides = () => axios.get(`${API}/my/guides`, { withCredentials: true }).then((r) => r.data);
export const getGuide = (token) => axios.get(`${API}/guides/${token}`).then((r) => r.data);
export const guidePdfUrl = (token) => `${API}/guides/${token}/pdf`;
