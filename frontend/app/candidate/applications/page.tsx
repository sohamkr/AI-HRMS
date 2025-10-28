"use client";
import { useState, useEffect } from 'react';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { supabase } from '@/lib/supabase';
import { Application, ApplicationStatus } from '@/types/job';
import ApplicationCard from '@/components/candidate/ApplicationCard';
import { useToast } from '@/hooks/use-toast';

export default function Applications() {
  const [activeTab, setActiveTab] = useState<string>('all');
  const [applications, setApplications] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const { toast } = useToast();

  useEffect(() => {
    fetchApplications();
  }, []);

  const fetchApplications = async () => {
    try {
      setLoading(true);
      setError(null);

      // Get current user
      const { data: { user }, error: authError } = await supabase.auth.getUser();
      if (authError || !user) {
        throw new Error('Please log in to view your applications');
      }

      // Get candidate ID from candidates table
      const { data: candidateData, error: candidateError } = await supabase
        .from('candidates')
        .select('id')
        .eq('user_id', user.id)
        .single();

      if (candidateError || !candidateData) {
        throw new Error('Candidate profile not found. Please complete your profile first.');
      }

      // Fetch applications with job details
      const { data: applicationsData, error: applicationsError } = await supabase
        .from('applications')
        .select(`
          *,
          job_postings!inner(
            id,
            title,
            location,
            employment_type,
            salary_range,
            department_id,
            companies!inner(name)
          )
        `)
        .eq('candidate_id', candidateData.id)
        .order('applied_at', { ascending: false });

      if (applicationsError) {
        throw applicationsError;
      }

      // Transform data to match frontend interface
      const transformedApplications: Application[] = applicationsData.map(app => ({
        ...app,
        job: {
          id: app.job_postings.id,
          title: app.job_postings.title,
          company: app.job_postings.companies.name,
          location: app.job_postings.location,
          type: app.job_postings.employment_type,
          experience: '', // Not available in current schema
          salary: app.job_postings.salary_range,
          description: '', // Not available in current schema
          requirements: [], // Not available in current schema
          postedDate: '', // Not available in current schema
          department: '' // Not available in current schema
        },
        status: mapScreeningStatus(app.screening_status),
        appliedDate: new Date(app.applied_at).toISOString().split('T')[0],
        lastUpdated: new Date(app.updated_at).toISOString().split('T')[0],
        notes: app.match_reason || undefined
      }));

      setApplications(transformedApplications);
    } catch (err: any) {
      console.error('Error fetching applications:', err);
      setError(err.message || 'Failed to load applications');
      toast({
        title: 'Error',
        description: err.message || 'Failed to load applications',
        variant: 'destructive',
      });
    } finally {
      setLoading(false);
    }
  };

  const mapScreeningStatus = (screeningStatus: string): ApplicationStatus => {
    switch (screeningStatus) {
      case 'Under Review':
        return 'pending';
      case 'Shortlisted':
        return 'shortlisted';
      case 'Rejected':
        return 'rejected';
      case 'Hired':
        return 'accepted';
      default:
        return 'pending';
    }
  };

  const getFilteredApplications = (status?: ApplicationStatus) => {
    if (!status) return applications;
    return applications.filter(app => app.status === status);
  };

  const statusCounts = {
    all: applications.length,
    pending: getFilteredApplications('pending').length,
    reviewing: getFilteredApplications('reviewing').length,
    shortlisted: getFilteredApplications('shortlisted').length,
    accepted: getFilteredApplications('accepted').length,
    rejected: getFilteredApplications('rejected').length,
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-3xl font-bold mb-2">My Applications</h1>
          <p className="text-muted-foreground">Loading your applications...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-3xl font-bold mb-2">My Applications</h1>
          <p className="text-muted-foreground text-red-600">{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold mb-2">My Applications</h1>
        <p className="text-muted-foreground">
          Track the status of your {applications.length} applications
        </p>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="grid w-full grid-cols-3 lg:grid-cols-6">
          <TabsTrigger value="all">
            All
            <Badge variant="secondary" className="ml-2">
              {statusCounts.all}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="pending">
            Pending
            <Badge variant="secondary" className="ml-2">
              {statusCounts.pending}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="reviewing">
            Reviewing
            <Badge variant="secondary" className="ml-2">
              {statusCounts.reviewing}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="shortlisted">
            Shortlisted
            <Badge variant="secondary" className="ml-2">
              {statusCounts.shortlisted}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="accepted">
            Accepted
            <Badge variant="secondary" className="ml-2">
              {statusCounts.accepted}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="rejected">
            Rejected
            <Badge variant="secondary" className="ml-2">
              {statusCounts.rejected}
            </Badge>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="all" className="mt-6">
          <ApplicationList applications={getFilteredApplications()} />
        </TabsContent>
        <TabsContent value="pending" className="mt-6">
          <ApplicationList applications={getFilteredApplications('pending')} />
        </TabsContent>
        <TabsContent value="reviewing" className="mt-6">
          <ApplicationList applications={getFilteredApplications('reviewing')} />
        </TabsContent>
        <TabsContent value="shortlisted" className="mt-6">
          <ApplicationList applications={getFilteredApplications('shortlisted')} />
        </TabsContent>
        <TabsContent value="accepted" className="mt-6">
          <ApplicationList applications={getFilteredApplications('accepted')} />
        </TabsContent>
        <TabsContent value="rejected" className="mt-6">
          <ApplicationList applications={getFilteredApplications('rejected')} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function ApplicationList({ applications }: { applications: Application[] }) {
  if (applications.length === 0) {
    return (
      <div className="text-center py-12">
        <p className="text-muted-foreground">No applications found</p>
      </div>
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {applications.map((application) => (
        <ApplicationCard key={application.id} application={application} />
      ))}
    </div>
  );
}
