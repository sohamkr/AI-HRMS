// import { Job } from '@/types/job';
// import { Button } from '@/components/ui/button';
// import {
//   Dialog,
//   DialogContent,
//   DialogDescription,
//   DialogFooter,
//   DialogHeader,
//   DialogTitle,
// } from '@/components/ui/dialog';
// import { Badge } from '@/components/ui/badge';
// import { Separator } from '@/components/ui/separator';
// import { Briefcase, MapPin, DollarSign, Calendar, Building } from 'lucide-react';
// import { toast } from 'sonner';
// import { useState } from 'react';
// import { Input } from '@/components/ui/input';
// import { Textarea } from '@/components/ui/textarea';
// import { Label } from '@/components/ui/label';
// import { supabase } from '@/lib/supabase';
// import { useToast } from '@/hooks/use-toast';
// import { useAuth } from '@/components/AuthProvider';

// interface JobDetailsDialogProps {
//   job: Job | null;
//   open: boolean;
//   onOpenChange: (open: boolean) => void;
//   onApplicationSuccess?: () => void;
// }

// export default function JobDetailsDialog({ job, open, onOpenChange, onApplicationSuccess }: JobDetailsDialogProps) {
//   const [showApplicationForm, setShowApplicationForm] = useState(false);
//   const [applicationData, setApplicationData] = useState({
//     first_name: '',
//     last_name: '',
//     email: '',
//     cover_letter: '',
//     resume_url: '',
//     additional_info: '',
//     availability: ''
//   });
//   const [isSubmitting, setIsSubmitting] = useState(false);
//   const { toast } = useToast();
//   const { user, session } = useAuth();

//   if (!job) return null;

//   const handleApplyClick = () => {
//     setShowApplicationForm(true);
//   };

//   const handleFormSubmit = async (e: React.FormEvent) => {
//     e.preventDefault();
//     setIsSubmitting(true);

//     try {
//       // Get current user
//       const { data: { user }, error: authError } = await supabase.auth.getUser();
//       if (authError || !user) {
//         throw new Error('Please log in to apply for jobs');
//       }

//       // Check if candidate profile exists
//       const { data: candidateData, error: candidateError } = await supabase
//         .from('candidates')
//         .select('*')
//         .eq('user_id', user.id)
//         .single();
      
//         console.log('Candidate Data:', candidateData);
//         console.log('User ID:', user.id);
//         console.log('Candidate Error:', candidateError);

//       if (candidateError || !candidateData) {
//         throw new Error('Candidate profile not found. Please complete your profile first.');
//       }

//       // Check if already applied
//       const { data: existingApplication } = await supabase
//         .from('applications')
//         .select('*')
//         .eq('job_id', job.id)
//         .eq('candidate_id', candidateData.id)
//         .single();

//       if (existingApplication) {
//         throw new Error('You have already applied for this job');
//       }

//       // Submit application
//       const applicationPayload = {
//         first_name: applicationData.first_name,
//         last_name: applicationData.last_name,
//         email: applicationData.email,
//         cover_letter: applicationData.cover_letter || null,
//         resume_url: applicationData.resume_url || null,
//         additional_info: applicationData.additional_info || null,
//         availability: applicationData.availability
//       };

//       const token = session?.access_token;

//       const response = await fetch(`${process.env.NEXT_PUBLIC_BACKEND_URL || 'http://localhost:8000'}/jobs/${job.id}/apply`, {
//         method: 'POST',
//         headers: {
//           'Content-Type': 'application/json',
//           'Authorization': `Bearer ${token || ''}`
//         },
//         body: JSON.stringify(applicationPayload)
//       });

//       if (!response.ok) {
//         const errorData = await response.json();
//         throw new Error(errorData.detail || 'Failed to submit application');
//       }

//       toast({
//         title: 'Application submitted successfully!',
//         description: `Your application for ${job.title} has been received.`,
//       });

//       onApplicationSuccess?.();
//       onOpenChange(false);
//       setShowApplicationForm(false);

//     } catch (error: any) {
//       console.error('Application error:', error);
//       toast({
//         title: 'Application failed',
//         description: error.message || 'Failed to submit application. Please try again.',
//         variant: 'destructive',
//       });
//     } finally {
//       setIsSubmitting(false);
//     }
//   };

//   const daysAgo = Math.floor((new Date().getTime() - new Date(job.postedDate).getTime()) / (1000 * 60 * 60 * 24));

//   if (showApplicationForm) {
//     return (
//       <Dialog open={open} onOpenChange={onOpenChange}>
//         <DialogContent className="max-w-2xl">
//           <DialogHeader>
//             <DialogTitle>Apply for {job.title}</DialogTitle>
//             <DialogDescription>
//               Please fill out the application form below. All fields marked with * are required.
//             </DialogDescription>
//           </DialogHeader>

//           <form onSubmit={handleFormSubmit} className="space-y-4">
//             <div className="grid grid-cols-2 gap-4">
//               <div>
//                 <Label htmlFor="first_name">First Name *</Label>
//                 <Input
//                   id="first_name"
//                   value={applicationData.first_name}
//                   onChange={(e) => setApplicationData(prev => ({ ...prev, first_name: e.target.value }))}
//                   required
//                 />
//               </div>
//               <div>
//                 <Label htmlFor="last_name">Last Name *</Label>
//                 <Input
//                   id="last_name"
//                   value={applicationData.last_name}
//                   onChange={(e) => setApplicationData(prev => ({ ...prev, last_name: e.target.value }))}
//                   required
//                 />
//               </div>
//             </div>

//             <div>
//               <Label htmlFor="email">Email *</Label>
//               <Input
//                 id="email"
//                 type="email"
//                 value={applicationData.email}
//                 onChange={(e) => setApplicationData(prev => ({ ...prev, email: e.target.value }))}
//                 required
//               />
//             </div>

//             <div>
//               <Label htmlFor="availability">Availability *</Label>
//               <Input
//                 id="availability"
//                 placeholder="e.g., Immediately, 2 weeks notice, etc."
//                 value={applicationData.availability}
//                 onChange={(e) => setApplicationData(prev => ({ ...prev, availability: e.target.value }))}
//                 required
//               />
//             </div>

//             <div>
//               <Label htmlFor="cover_letter">Cover Letter</Label>
//               <Textarea
//                 id="cover_letter"
//                 placeholder="Tell us why you're interested in this position..."
//                 value={applicationData.cover_letter}
//                 onChange={(e) => setApplicationData(prev => ({ ...prev, cover_letter: e.target.value }))}
//                 rows={4}
//               />
//             </div>

//             <div>
//               <Label htmlFor="resume_url">Resume URL</Label>
//               <Input
//                 id="resume_url"
//                 placeholder="https://..."
//                 value={applicationData.resume_url}
//                 onChange={(e) => setApplicationData(prev => ({ ...prev, resume_url: e.target.value }))}
//               />
//             </div>

//             <div>
//               <Label htmlFor="additional_info">Additional Information</Label>
//               <Textarea
//                 id="additional_info"
//                 placeholder="Any additional information you'd like to share..."
//                 value={applicationData.additional_info}
//                 onChange={(e) => setApplicationData(prev => ({ ...prev, additional_info: e.target.value }))}
//                 rows={3}
//               />
//             </div>

//             <DialogFooter>
//               <Button
//                 type="button"
//                 variant="outline"
//                 onClick={() => setShowApplicationForm(false)}
//                 disabled={isSubmitting}
//               >
//                 Back
//               </Button>
//               <Button type="submit" disabled={isSubmitting}>
//                 {isSubmitting ? 'Submitting...' : 'Submit Application'}
//               </Button>
//             </DialogFooter>
//           </form>
//         </DialogContent>
//       </Dialog>
//     );
//   }

//   return (
//     <Dialog open={open} onOpenChange={onOpenChange}>
//       <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
//         <DialogHeader>
//           <div className="flex items-start justify-between gap-4">
//             <div>
//               <DialogTitle className="text-2xl mb-2">{job.title}</DialogTitle>
//               <DialogDescription className="flex flex-col gap-2">
//                 <span className="flex items-center gap-2">
//                   <Building className="h-4 w-4" />
//                   <span>{job.company}</span>
//                 </span>
//                 <span className="flex flex-wrap gap-3 text-sm">
//                   <span className="flex items-center gap-1">
//                     <MapPin className="h-4 w-4" />
//                     <span>{job.location}</span>
//                   </span>
//                   <span className="flex items-center gap-1">
//                     <Briefcase className="h-4 w-4" />
//                     <span>{job.experience}</span>
//                   </span>
//                   <span className="flex items-center gap-1">
//                     <DollarSign className="h-4 w-4" />
//                     <span>{job.salary}</span>
//                   </span>
//                   <span className="flex items-center gap-1">
//                     <Calendar className="h-4 w-4" />
//                     <span>Posted {daysAgo === 0 ? 'today' : `${daysAgo} days ago`}</span>
//                   </span>
//                 </span>
//               </DialogDescription>
//             </div>
//             <Badge variant="secondary">{job.type}</Badge>
//           </div>
//         </DialogHeader>

//         <Separator />

//         <div className="space-y-6">
//           <div>
//             <h3 className="text-lg font-semibold mb-3">Job Description</h3>
//             <p className="text-muted-foreground">{job.description}</p>
//           </div>

//           <div>
//             <h3 className="text-lg font-semibold mb-3">Requirements</h3>
//             <ul className="space-y-2">
//               {job.requirements.map((req, index) => (
//                 <li key={index} className="flex items-start gap-2">
//                   <span className="text-primary mt-1">•</span>
//                   <span className="text-muted-foreground">{req}</span>
//                 </li>
//               ))}
//             </ul>
//           </div>

//           <div className="flex gap-4 p-4 bg-muted/50 rounded-lg">
//             <div>
//               <p className="text-sm text-muted-foreground">Department</p>
//               <p className="font-medium">{job.department}</p>
//             </div>
//             <Separator orientation="vertical" />
//             <div>
//               <p className="text-sm text-muted-foreground">Employment Type</p>
//               <p className="font-medium">{job.type}</p>
//             </div>
//           </div>
//         </div>

//         <DialogFooter>
//           <Button variant="outline" onClick={() => onOpenChange(false)}>
//             Close
//           </Button>
//           <Button onClick={handleApplyClick}>
//             Apply for this position
//           </Button>
//         </DialogFooter>
//       </DialogContent>
//     </Dialog>
//   );
// }
"use client";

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
import { Briefcase, MapPin, DollarSign, Calendar, Building } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';
import { useAuth } from '@/components/AuthProvider';
import { supabase } from '@/lib/supabase';
import { useState } from 'react';

interface JobDetailsDialogProps {
  job: Job | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onApplicationSuccess?: () => void;
}

export default function JobDetailsDialog({
  job,
  open,
  onOpenChange,
  onApplicationSuccess,
}: JobDetailsDialogProps) {
  const { toast } = useToast();
  const { user, session } = useAuth();
  const [isApplying, setIsApplying] = useState(false);

  if (!job) return null;

  const handleApplyNow = async () => {
    if (!user || !session) {
      toast({
        title: 'Login required',
        description: 'Please log in to apply for this job.',
        variant: 'destructive',
      });
      return;
    }

    setIsApplying(true);

    try {
      // Get candidate_id and name
      const { data: candidateData, error: candidateError } = await supabase
        .from('candidates')
        .select('id, first_name, last_name')
        .eq('user_id', user.id)
        .single();

      if (candidateError || !candidateData) {
        throw new Error('Candidate profile not found. Please complete your profile first.');
      }

      const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || 'http://localhost:8000';

      const response = await fetch(`${backendUrl}/jobs/${job.id}/apply`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${session.access_token}`,
        },
        body: JSON.stringify({
          candidate_id: candidateData.id,
          candidate_name: `${candidateData.first_name} ${candidateData.last_name}`,
          job_title: job.title,
        }),
      });

      const data = await response.json();

      if (!response.ok) throw new Error(data.detail || 'Failed to apply');

      toast({
        title: 'Application Submitted 🎯',
        description: 'Resume evaluation has started in the background.',
      });

      onApplicationSuccess?.();
      onOpenChange(false);
    } catch (err: any) {
      console.error('Application error:', err);
      toast({
        title: 'Error',
        description: err.message || 'Could not submit application',
        variant: 'destructive',
      });
    } finally {
      setIsApplying(false);
    }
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
                <span className="flex items-center gap-2">
                  <Building className="h-4 w-4" />
                  <span>{job.company}</span>
                </span>
                <span className="flex flex-wrap gap-3 text-sm">
                  <span className="flex items-center gap-1">
                    <MapPin className="h-4 w-4" />
                    <span>{job.location}</span>
                  </span>
                  <span className="flex items-center gap-1">
                    <Briefcase className="h-4 w-4" />
                    <span>{job.experience}</span>
                  </span>
                  <span className="flex items-center gap-1">
                    <DollarSign className="h-4 w-4" />
                    <span>{job.salary}</span>
                  </span>
                  <span className="flex items-center gap-1">
                    <Calendar className="h-4 w-4" />
                    <span>Posted {daysAgo === 0 ? 'today' : `${daysAgo} days ago`}</span>
                  </span>
                </span>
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

          <div className="flex gap-4 p-4 bg-muted/50 rounded-lg">
            <div>
              <p className="text-sm text-muted-foreground">Department</p>
              <p className="font-medium">{job.department}</p>
            </div>
            <Separator orientation="vertical" />
            <div>
              <p className="text-sm text-muted-foreground">Employment Type</p>
              <p className="font-medium">{job.type}</p>
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          <Button onClick={handleApplyNow} disabled={isApplying}>
            {isApplying ? 'Submitting...' : 'Apply Now'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
