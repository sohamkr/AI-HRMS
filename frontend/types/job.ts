export type ApplicationStatus = 'pending' | 'reviewing' | 'shortlisted' | 'rejected' | 'accepted';

export interface Job {
  id: string;
  title: string;
  company: string;
  location: string;
  type: string; // Updated to string to match API employment_type
  experience: string;
  salary: string;
  description: string;
  requirements: string[];
  postedDate: string;
  department: string;
}

export interface Application {
  id: string;
  job_id: string;
  candidate_id: string;
  title: string | null;
  ai_score: number | null;
  match_reason: string | null;
  screening_status: string;
  applied_at: string;
  updated_at: string;
  cover_letter: string | null;
  resume_url: string | null;
  additional_info: string | null;
  availabilty: string | null;
  job: Job;
  status: ApplicationStatus;
  appliedDate: string;
  lastUpdated: string;
  notes?: string;
}

export interface CandidateProfile {
  id: string;
  name: string;
  email: string;
  phone: string;
  location: string;
  experience: string;
  skills: string[];
  education: string;
  resume?: string;
}
