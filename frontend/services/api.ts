import axios from 'axios';

// API client configuration
const apiClient = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || '/api',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 60000, // 60 second timeout
});

// Request interceptor
apiClient.interceptors.request.use(
  (config) => {
    // Add any auth tokens here if needed
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    console.error('API Error:', error);

    // Transform error for consistent handling
    const errorMessage =
      error.response?.data?.detail ||
      error.response?.data?.message ||
      error.message ||
      'An unexpected error occurred';

    return Promise.reject(new Error(errorMessage));
  }
);

// Types
export interface ChatRequest {
  message: string;
  session_id?: string;
  stream?: boolean;
}

export interface ChatResponse {
  response: string;
  sources?: Array<{
    source: string;
    score: number;
    content?: string;
  }>;
  session_id: string;
  tokens_used?: number;
}

export interface ChatMessage {
  message: string;
  session_id: string;
}

export interface IngestResponse {
  success: boolean;
  document_id: string;
  chunks_processed: number;
  message: string;
}

// API functions
export const sendChatMessage = async (data: ChatRequest): Promise<ChatResponse> => {
  const response = await apiClient.post<ChatResponse>('/chat', data);
  return response.data;
};

export const uploadDocument = async (file: File): Promise<IngestResponse> => {
  const formData = new FormData();
  formData.append('file', file);

  const response = await apiClient.post<IngestResponse>('/ingest', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const ingestUrl = async (url: string): Promise<IngestResponse> => {
  const formData = new FormData();
  formData.append('url', url);

  const response = await apiClient.post<IngestResponse>('/ingest', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const ingestText = async (text: string): Promise<IngestResponse> => {
  const formData = new FormData();
  formData.append('text', text);

  const response = await apiClient.post<IngestResponse>('/ingest', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const checkHealth = async (): Promise<{
  status: string;
  service: string;
  version: string;
}> => {
  const response = await apiClient.get('/health');
  return response.data;
};

export default apiClient;
