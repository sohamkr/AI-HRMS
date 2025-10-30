// app/employee/performance/page.tsx
'use client';

import { useEffect, useState } from "react";
import { TrendingUp } from "lucide-react";
import { supabase } from "@/lib/supabase";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/simple-progress";
import { useToast } from "@/hooks/use-toast";

// Types matching your performance_scores schema
type EmployeeRow = {
  id: string;
  first_name: string;
  last_name: string;
  email?: string | null;
  overall_avg?: number | null;
};

type Perf = {
  id: string;
  employee_id: string;
  reviewer_id: string;
  review_period: string | null;
  quality_score: number;
  productivity_score: number;
  teamwork_score: number;
  communication_score: number;
  overall_score: number;
  comments?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
};

export default function EmployeePerformancePage() {
  const [employee, setEmployee] = useState<EmployeeRow | null>(null);
  const [records, setRecords] = useState<Perf[]>([]);
  const [avgOverall, setAvgOverall] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const { toast } = useToast();

  const [month, setMonth] = useState<string>("");
  const [monthAvg, setMonthAvg] = useState<number | null>(null);

  useEffect(() => {
    void load();
  }, []);

  useEffect(() => {
    if (!employee?.id) return;

    const safeLoad = async () => {
      try {
        await load();
      } catch (e) {
        console.warn("safeLoad failed after realtime event", e);
      }
    };

    const perfChannel = supabase
      .channel(`public:perf_scores_employee_${employee.id}`)
      .on(
        "postgres_changes",
        { event: "*", schema: "public", table: "performance_scores" },
        (payload) => {
          console.info("[realtime/performance_scores] event received:", payload);
          void safeLoad();
        }
      )
      .subscribe();

    const empChannel = supabase
      .channel(`public:employees_${employee.id}`)
      .on(
        "postgres_changes",
        { event: "*", schema: "public", table: "employees" },
        (payload) => {
          console.info("[realtime/employees] event received:", payload);
          void safeLoad();
        }
      )
      .subscribe();

    return () => {
      try {
        perfChannel.unsubscribe();
      } catch {
        try {
          // @ts-ignore
          supabase.removeChannel?.(perfChannel);
        } catch {}
      }
      try {
        empChannel.unsubscribe();
      } catch {
        try {
          // @ts-ignore
          supabase.removeChannel?.(empChannel);
        } catch {}
      }
    };
  }, [employee?.id]);

  async function load() {
    setLoading(true);
    try {
      const {
        data: { user },
        error: userErr,
      } = await supabase.auth.getUser();

      if (userErr || !user) {
        toast({ title: "Not signed in", variant: "destructive" });
        setEmployee(null);
        setRecords([]);
        setAvgOverall(0);
        setLoading(false);
        return;
      }

      const email = user.email ?? null;
      if (!email) {
        toast({ title: "No email on user", variant: "destructive" });
        setEmployee(null);
        setRecords([]);
        setAvgOverall(0);
        setLoading(false);
        return;
      }

      const { data: empRow, error: empErr } = await supabase
        .from("employees")
        .select("id, first_name, last_name, email, overall_avg")
        .eq("email", email)
        .maybeSingle();

      if (empErr) {
        console.error("Employee lookup error:", empErr);
        toast({ title: "Failed to load profile", variant: "destructive" });
        setEmployee(null);
        setRecords([]);
        setAvgOverall(0);
        setLoading(false);
        return;
      }
      if (!empRow) {
        setEmployee(null);
        setRecords([]);
        setAvgOverall(0);
        setLoading(false);
        return;
      }

      setEmployee(empRow as EmployeeRow);

      // FIXED: Fetch and sort in JavaScript for reliable ordering
      const { data: recsRaw, error: recErr } = await supabase
        .from("performance_scores")
        .select("*")
        .eq("employee_id", (empRow as EmployeeRow).id);

      if (recErr) {
        console.error("Error loading performance records:", recErr);
        toast({ title: "Failed to load performance", variant: "destructive" });
        setRecords([]);
        setAvgOverall(0);
        setLoading(false);
        return;
      }

      const recs = (recsRaw ?? []) as Perf[];
      
      // FIXED: Sort in JavaScript for consistent, reliable ordering
      const sortedRecs = recs.sort((a, b) => {
        // Use created_at as the primary sort field (most recent first)
        const dateA = a.created_at ? new Date(a.created_at).getTime() : 0;
        const dateB = b.created_at ? new Date(b.created_at).getTime() : 0;
        return dateB - dateA; // Descending order (newest first)
      });

      setRecords(sortedRecs);

      const empOverall = (empRow as EmployeeRow).overall_avg;
      if (typeof empOverall === "number") {
        setAvgOverall(empOverall);
      } else {
        const avg =
          sortedRecs.length > 0
            ? sortedRecs.reduce((acc: number, r: any) => acc + (Number(r.overall_score ?? 0) || 0), 0) / sortedRecs.length
            : 0;
        setAvgOverall(Math.round(avg));
      }

      setMonthAvg(null);
    } catch (err) {
      console.error("Unexpected error loading performance:", err);
      toast({ title: "Unexpected error", variant: "destructive" });
      setRecords([]);
      setAvgOverall(0);
    } finally {
      setLoading(false);
    }
  }

  function parseRecordDate(r: Perf) {
    const dateStr = (r.review_period && String(r.review_period)) || (r.created_at && String(r.created_at));
    if (!dateStr) return null;
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return null;
    return d;
  }

  function computeMonthAverage(yyyyMm: string) {
    if (!yyyyMm) return null;
    const [yStr, mStr] = yyyyMm.split("-");
    const year = Number(yStr);
    const monthIndex = Number(mStr) - 1;
    const monthStart = new Date(Date.UTC(year, monthIndex, 1));
    const monthEnd = new Date(Date.UTC(year, monthIndex + 1, 0, 23, 59, 59, 999));

    const filtered = records.filter((r) => {
      const d = parseRecordDate(r);
      if (!d) return false;
      return d.getTime() >= monthStart.getTime() && d.getTime() <= monthEnd.getTime();
    });

    if (filtered.length === 0) return null;
    const avg = filtered.reduce((acc, r) => acc + Number(r.overall_score ?? 0), 0) / filtered.length;
    return Math.round(avg);
  }

  function handleShowMonthAvg() {
    if (!month) {
      setMonthAvg(null);
      return;
    }
    const avg = computeMonthAverage(month);
    setMonthAvg(avg);
  }

  function toPct(overall: number) {
    if (!Number.isFinite(overall)) return 0;
    if (overall <= 5) return Math.round((overall / 5) * 100);
    return Math.max(0, Math.min(100, Math.round(overall)));
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">Performance</h1>
        <p className="text-slate-600 mt-1">Your evaluations and history</p>
      </div>

      <Card className="border-slate-200">
        <CardHeader>
          <CardTitle className="text-xl flex items-center gap-2">
            <TrendingUp className="text-purple-600" /> Overview
          </CardTitle>
          <CardDescription>Your average and recent records</CardDescription>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-slate-500">Loading...</p>
          ) : !employee ? (
            <p className="text-sm text-slate-500">No linked employee profile found for this account.</p>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-slate-600">Employee</p>
                  <p className="text-lg font-semibold">
                    {employee.first_name} {employee.last_name}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-sm text-slate-600">Average Overall</p>
                  <p className="text-2xl font-semibold">{avgOverall ?? 0}</p>
                  <p className="text-xs text-slate-500">(Default overall — aggregated)</p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <label className="text-sm text-slate-600">Check month</label>
                <input
                  type="month"
                  value={month}
                  onChange={(e) => setMonth(e.target.value)}
                  className="border rounded px-2 py-1"
                />
                <button
                  onClick={() => handleShowMonthAvg()}
                  className="ml-2 bg-gray-600 text-white px-3 py-1 rounded hover:bg-gray-700"
                >
                  Show Month Avg
                </button>

                {monthAvg !== null && (
                  <div className="ml-4 text-sm">
                    Month average: <strong>{monthAvg}</strong>
                  </div>
                )}
              </div>

              <div>
                <p className="text-sm text-slate-600 mb-2">Recent Evaluations</p>
                {records.length === 0 ? (
                  <p className="text-sm text-slate-500">No performance records yet.</p>
                ) : (
                  <div className="space-y-3">
                    {records.map((r) => {
                      const overall = Number(r.overall_score ?? 0);
                      const pct = toPct(overall);
                      const periodDisplay =
                        r.review_period ?? (r.created_at ? new Date(r.created_at).toISOString().slice(0, 10) : "—");
                      const createdDisplay = r.created_at ? new Date(r.created_at).toLocaleDateString() : "";

                      return (
                        <div key={r.id} className="p-3 border rounded-lg">
                          <div className="flex items-center justify-between">
                            <div className="text-sm font-semibold">Period: {periodDisplay}</div>
                            <div className="text-sm text-slate-500">{createdDisplay}</div>
                          </div>

                          <div className="mt-2 text-sm text-slate-700">
                            <div>
                              Overall: <strong>{overall}</strong>
                            </div>
                            <div>
                              Quality: {r.quality_score} • Productivity: {r.productivity_score}
                            </div>
                            <div>
                              Teamwork: {r.teamwork_score} • Communication: {r.communication_score}
                            </div>
                            <div className="mt-2">{r.comments || "—"}</div>
                            <div className="mt-2">
                              <Progress value={pct} className="h-2" />
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}