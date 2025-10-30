"use client";

import { useRef } from "react";
import { toast } from "sonner";
import { useAuth } from "@/components/AuthProvider";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import {
  User,
  Mail,
  Phone,
  MapPin,
  Briefcase,
  GraduationCap,
  FileText,
  Edit,
} from "lucide-react";

import { mockProfile } from "@/data/mockData";

export default function Profile() {
  const { user } = useAuth();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // ==========================
  // 1️⃣ Edit Profile (placeholder)
  // ==========================
  const handleEdit = () => {
    toast.info("Edit profile functionality coming soon!");
  };

  // ==========================
  // 2️⃣ Upload Resume — trigger file input
  // ==========================
  const handleUploadClick = () => {
    fileInputRef.current?.click();
  };

  // ==========================
  // 3️⃣ Handle File Upload
  // ==========================
  const handleFileChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    toast("📄 Uploading resume...");

    const formData = new FormData();
    formData.append("file", file);
    formData.append("candidate_id", user?.id || "");
    formData.append(
      "candidate_name",
      user?.user_metadata?.full_name || user?.email || "Unknown Candidate"
    );

    try {
      const res = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/resume/upload_resume/`,
        {
          method: "POST",
          body: formData,
        }
      );

      const data = await res.json();
      if (res.ok && data.status === "processing") {
        toast.success("✅ Resume uploaded! Parsing will begin shortly.");
      } else {
        toast.error(data?.message || "Resume upload failed.");
      }
    } catch (err) {
      console.error(err);
      toast.error("Error uploading resume. Please try again.");
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  // ==========================
  // JSX UI
  // ==========================
  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold mb-2">My Profile</h1>
          <p className="text-muted-foreground">
            Manage your personal information
          </p>
        </div>
        <Button onClick={handleEdit}>
          <Edit className="h-4 w-4 mr-2" />
          Edit Profile
        </Button>
      </div>

      {/* Profile Info */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-4">
            <div className="h-20 w-20 rounded-full bg-primary/10 flex items-center justify-center">
              <User className="h-10 w-10 text-primary" />
            </div>
            <div>
              <CardTitle className="text-2xl">
                {user?.user_metadata?.full_name || mockProfile.name}
              </CardTitle>
              <p className="text-muted-foreground">
                {user?.email || mockProfile.email}
              </p>
            </div>
          </div>
        </CardHeader>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Contact Info */}
        <Card>
          <CardHeader>
            <CardTitle>Contact Information</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-3">
              <Mail className="h-5 w-5 text-muted-foreground" />
              <div>
                <p className="text-sm text-muted-foreground">Email</p>
                <p className="font-medium">
                  {user?.email || mockProfile.email}
                </p>
              </div>
            </div>
            <Separator />
            <div className="flex items-center gap-3">
              <Phone className="h-5 w-5 text-muted-foreground" />
              <div>
                <p className="text-sm text-muted-foreground">Phone</p>
                <p className="font-medium">{mockProfile.phone}</p>
              </div>
            </div>
            <Separator />
            <div className="flex items-center gap-3">
              <MapPin className="h-5 w-5 text-muted-foreground" />
              <div>
                <p className="text-sm text-muted-foreground">Location</p>
                <p className="font-medium">{mockProfile.location}</p>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Professional Info */}
        <Card>
          <CardHeader>
            <CardTitle>Professional Information</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-3">
              <Briefcase className="h-5 w-5 text-muted-foreground" />
              <div>
                <p className="text-sm text-muted-foreground">Experience</p>
                <p className="font-medium">{mockProfile.experience}</p>
              </div>
            </div>
            <Separator />
            <div className="flex items-center gap-3">
              <GraduationCap className="h-5 w-5 text-muted-foreground" />
              <div>
                <p className="text-sm text-muted-foreground">Education</p>
                <p className="font-medium">{mockProfile.education}</p>
              </div>
            </div>
            <Separator />
            <div className="flex items-center gap-3">
              <FileText className="h-5 w-5 text-muted-foreground" />
              <div>
                <p className="text-sm text-muted-foreground">Resume</p>
                <p className="font-medium text-primary hover:underline cursor-pointer">
                  {mockProfile.resume || "Upload your resume below"}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Skills */}
      <Card>
        <CardHeader>
          <CardTitle>Skills</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {mockProfile.skills.map((skill) => (
              <Badge key={skill} variant="secondary" className="text-sm py-1 px-3">
                {skill}
              </Badge>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Account Actions */}
      <Card>
        <CardHeader>
          <CardTitle>Account Settings</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Button
            variant="outline"
            className="w-full justify-start"
            onClick={handleEdit}
          >
            <User className="h-4 w-4 mr-2" />
            Update Personal Information
          </Button>

          {/* ✅ Upload Resume Button */}
          <Button
            variant="outline"
            className="w-full justify-start"
            onClick={handleUploadClick}
          >
            <FileText className="h-4 w-4 mr-2" />
            Upload New Resume
          </Button>

          {/* Hidden File Input */}
          <input
            type="file"
            accept="application/pdf"
            ref={fileInputRef}
            onChange={handleFileChange}
            className="hidden"
          />

          <Button
            variant="outline"
            className="w-full justify-start"
            onClick={handleEdit}
          >
            <Mail className="h-4 w-4 mr-2" />
            Change Password
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
