const BASE_URL = 'http://127.0.0.1:8000/api';

export const api = {
  createJob: async (data) => {
    const response = await fetch(`${BASE_URL}/create_job`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  getJobOutput: async (title) => {
    const response = await fetch(`${BASE_URL}/job_output?title=${encodeURIComponent(title)}`);
    return response.json();
  },

  improviseJD: async (data) => {
    const response = await fetch(`${BASE_URL}/jd_improvise`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  countResponses: async (data) => {
    const response = await fetch(`${BASE_URL}/count_responses`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  proceed: async (data) => {
    const response = await fetch(`${BASE_URL}/proceed`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  sendInterview: async (data) => {
    const response = await fetch(`${BASE_URL}/send_interview`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  getDetails: async (data) => {
    const response = await fetch(`${BASE_URL}/get_details`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  postFB: async (data) => {
    const response = await fetch(`${BASE_URL}/post_fb`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return response.json();
  },

  getThreads: async () => {
    const response = await fetch(`${BASE_URL}/threads`);
    return response.json();
  },

  getThreadDetails: async (threadId) => {
    const response = await fetch(`${BASE_URL}/thread/${threadId}`);
    return response.json();
  },

  deleteThread: async (threadId) => {
    const response = await fetch(`${BASE_URL}/thread/${threadId}`, {
      method: 'DELETE',
    });
    return response.json();
  },
};
