import { SupportDomainKey } from './domain';

export type WebSearchMode = 'auto' | 'on' | 'off';
export type ExecutionMode = 'llm_only' | 'rag_only' | 'web_only' | 'hybrid_rag_web';
export type WebSearchStatus =
  | 'skipped'
  | 'ok'
  | 'empty'
  | 'not_configured'
  | 'timeout'
  | 'rate_limited'
  | 'unavailable';

export interface ChatTurn {
  role: 'user' | 'model' | 'assistant';
  content: string;
}

export interface MentorSourceReference {
  source_id: string;
  title: string;
  category: string;
  topic?: string;
  section?: string;
  source_path: string;
  source_type?: 'knowledge_base' | 'web';
  citation_index?: number | null;
  url?: string | null;
  domain?: string | null;
  published_date?: string | null;
  retrieved_at?: string | null;
  excerpt?: string;
  document_version?: string;
  score?: number;
}

export type GroundingMode = 'knowledge_grounded' | 'general_guidance';

export interface ChatMessageItem {
  id: string;
  role: 'user' | 'model';
  content: string;
  interrupted?: boolean;
  sources?: MentorSourceReference[];
  webSources?: MentorSourceReference[];
  groundingMode?: GroundingMode;
  executionMode?: ExecutionMode;
  searchStatus?: WebSearchStatus;
  searchDisclosure?: string | null;
  createdAt?: string;
}

export interface ConversationSession {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messages: ChatMessageItem[];
}

export interface StarterPrompt {
  id: string;
  category: SupportDomainKey;
  badge: string;
  prompt: string;
}

export interface MentorErrorState {
  message: string;
  code?: string;
  retryable: boolean;
  interrupted?: boolean;
  rateLimited?: boolean;
}

export interface ExternalPromptRequest {
  prompt: string;
  category: SupportDomainKey;
  nonce: number;
}

export interface CareerProfileContextPayload {
  education_level: string;
  target_role: string;
  current_skills: string;
  career_goals: string;
  preferred_learning_style?: string;
}

export interface ChatSuccessResponse {
  reply: string;
  success: boolean;
  sources?: MentorSourceReference[];
  web_sources?: MentorSourceReference[];
  grounding_mode?: GroundingMode;
  execution_mode?: ExecutionMode;
  search_status?: WebSearchStatus;
  search_disclosure?: string | null;
  session_id?: string | null;
}

export interface ChatErrorResponse {
  success?: boolean;
  detail?: unknown;
  error?: {
    code?: string;
    message?: string;
    interrupted?: boolean;
    fields?: string[];
  };
}

export interface KnowledgeDocumentSummary {
  source_id: string;
  title: string;
  category: string;
  topic?: string;
  audience: string;
  source_path: string;
  sections: string[];
  summary: string;
  chunk_count: number;
  document_version?: string;
}

export interface KnowledgeCatalogResponse {
  index_available: boolean;
  document_count: number;
  chunk_count: number;
  documents: KnowledgeDocumentSummary[];
}

export interface MentorStatusResponse {
  api_key_configured: boolean;
  assistant_ready?: boolean;
  knowledge_index_loaded: boolean;
  knowledge_document_count: number;
  knowledge_chunk_count: number;
  retrieval_backend?: string;
  streaming_supported: boolean;
  web_search_available?: boolean;
}

export interface CareerPlanRequestPayload {
  target_role: string;
  current_skills?: string;
  career_goals?: string;
  education_level?: string;
}

export interface CareerPlanSuggestedTask {
  category: 'skills' | 'projects' | 'interview';
  milestone: string;
  title: string;
  rationale?: string;
}

export interface CareerPlanResponse {
  target_role: string;
  summary: string;
  tasks: CareerPlanSuggestedTask[];
  sources: MentorSourceReference[];
  grounding_mode: GroundingMode;
  success: boolean;
}
