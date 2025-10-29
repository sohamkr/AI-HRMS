'use client';

import { useState } from 'react';
import { Job } from '@/types/job';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { Briefcase, MapPin, DollarSign, Calendar, Building, FileText } from 'lucide-react';
import { toast } from 'sonner';
import { useAuth } from '@/components/AuthProvider';

interface JobDetailsDialogProps {
  job: Job | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

interface ResumeAnalysis {
  match_score: number;
  strengths: string[];
  missing_skills: string[];
  summary: string;
  status: string;
}

export default function JobDetailsDialog({ job, open, onOpenChange }: JobDetailsDialogProps) {
  const { user } = useAuth();
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [analysis, setAnalysis] = useState<ResumeAnalysis | null>(null);

  if (!job) return null;

  const handleResumeUpload = async () => {
    if (!resumeFile) {
      toast.error('Please select a resume before uploading.');
      return;
    }

    setUploading(true);
    const formData = new FormData();
    formData.append('file', resumeFile);
    formData.append('candidate_id', user?.id || '');
    formData.append('candidate_name', user?.user_metadata?.full_name || user?.email || 'Unknown Candidate');
    formData.append('job_title', job.title);
    formData.append('job_description', job.description);

    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/resume/upload_resume/`, {
        method: 'POST',
        body: formData,
      });

      const data = await res.json();
      if (data.status === 'processing') {
        toast.message('Resume uploaded! Parsing in progress...');
        pollStatus(data.candidate_id);
      } else {
        toast.error('Resume upload failed.');
      }
    } catch (err) {
      console.error(err);
      toast.error('Failed to upload resume.');
    } finally {
      setUploading(false);
    }
  };

  const pollStatus = async (candidateId: string) => {
    const interval = setInterval(async () => {
      try {
        const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/resume/resume_status/${candidateId}`);
        const data = await res.json();

        if (data.status === 'completed') {
          clearInterval(interval);
          toast.success('✅ Resume analysis complete!');
          setAnalysis(data);
        }
      } catch (err) {
        console.error('Polling error:', err);
      }
    }, 4000);
  };

  const handleApply = () => {
    toast.success(`Application submitted for ${job.title}`);
    onOpenChange(false);
  };

  const daysAgo = Math.floor(
    (new Date().getTime() - new Date(job.postedDate).getTime()) / (1000 * 60 * 60 * 24)
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <div className="flex items-start justify-between gap-4">
            <div>
              <DialogTitle className="text-2xl mb-2">{job.title}</DialogTitle>
              <DialogDescription className="flex flex-col gap-2">
                <div className="flex items-center gap-2">
                  <Building className="h-4 w-4" />
                  <span>{job.company}</span>
                </div>
                <div className="flex flex-wrap gap-3 text-sm">
                  <div className="flex items-center gap-1">
                    <MapPin className="h-4 w-4" />
                    <span>{job.location}</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <Briefcase className="h-4 w-4" />
                    <span>{job.experience}</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <DollarSign className="h-4 w-4" />
                    <span>{job.salary}</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <Calendar className="h-4 w-4" />
                    <span>Posted {daysAgo === 0 ? 'today' : `${daysAgo} days ago`}</span>
                  </div>
                </div>
              </DialogDescription>
            </div>
            <Badge variant="secondary">{job.type}</Badge>
          </div>
        </DialogHeader>

        <Separator />

        <div className="space-y-6">
          <div>
            <h3 className="text-lg font-semibold mb-3">Job Description</h3>
            <p className="text-muted-foreground">{job.description}</p>
          </div>

          <div>
            <h3 className="text-lg font-semibold mb-3">Requirements</h3>
            <ul className="space-y-2">
              {job.requirements.map((req, index) => (
                <li key={index} className="flex items-start gap-2">
                  <span className="text-primary mt-1">•</span>
                  <span className="text-muted-foreground">{req}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* === Resume Upload Section === */}
          <div className="p-4 bg-muted/50 rounded-lg mt-6">
            <h3 className="text-lg font-semibold mb-2 flex items-center gap-2">
              <FileText className="h-5 w-5" /> Upload Resume
            </h3>
            <input
              type="file"
              accept="application/pdf"
              onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
              className="mb-3"
            />
            <Button onClick={handleResumeUpload} disabled={uploading}>
              {uploading ? 'Uploading...' : 'Upload & Parse Resume'}
            </Button>

            {analysis && (
              <div className="mt-4 space-y-2">
                <h4 className="font-semibold text-green-600">Resume Analysis Results:</h4>
                <p><b>Match Score:</b> {analysis.match_score}%</p>
                <p><b>Strengths:</b> {analysis.strengths?.join(', ')}</p>
                <p><b>Missing Skills:</b> {analysis.missing_skills?.join(', ')}</p>
                <p><b>Summary:</b> {analysis.summary}</p>
              </div>
            )}
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          <Button onClick={handleApply}>Apply for this position</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
