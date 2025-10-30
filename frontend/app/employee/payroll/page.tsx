'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { supabase } from '@/lib/supabase';
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  CardDescription,
} from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import { Label } from '@/components/ui/label';
import { Wallet, RefreshCw, Gift } from 'lucide-react';

// ---------- TYPES ----------
type EmployeeRow = {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  salary: number | null; // Annual gross
};

type BonusRow = {
  id: string;
  employee_id: string;
  amount: number;
  assigned_at?: string | null;
};

// ---------- TAX CONFIG ----------
const TAX_CONFIG = {
  newRegime: {
    label: 'New Regime (FY 2025–26)',
    standardDeduction: 75000,
    rebateThreshold: 700000,
    slabs: [
      { upto: 300000, rate: 0 },
      { upto: 700000, rate: 0.05 },
      { upto: 1000000, rate: 0.10 },
      { upto: 1200000, rate: 0.15 },
      { upto: 1500000, rate: 0.20 },
      { upto: Infinity, rate: 0.30 },
    ],
  },
  oldRegime: {
    label: 'Old Regime',
    standardDeduction: 50000,
    rebateThreshold: 500000,
    slabs: [
      { upto: 250000, rate: 0 },
      { upto: 500000, rate: 0.05 },
      { upto: 1000000, rate: 0.20 },
      { upto: Infinity, rate: 0.30 },
    ],
  },
  cessPercent: 4,
};

// ---------- TAX CALC FUNCTION ----------
function calcAnnualTax(annualGross: number, isNewRegime: boolean) {
  const config = isNewRegime ? TAX_CONFIG.newRegime : TAX_CONFIG.oldRegime;
  const { standardDeduction, rebateThreshold, slabs } = config;

  const taxable = Math.max(0, annualGross - standardDeduction);
  if (taxable <= rebateThreshold) return 0;

  let prev = 0;
  let tax = 0;
  for (const { upto, rate } of slabs) {
    if (taxable <= prev) break;
    const slabAmount = Math.min(taxable - prev, upto - prev);
    tax += slabAmount * rate;
    prev = upto;
  }

  const cess = tax * (TAX_CONFIG.cessPercent / 100);
  return tax + cess;
}

// ---------- MAIN PAGE ----------
export default function PayrollPage() {
  const [employee, setEmployee] = useState<EmployeeRow | null>(null);
  const [bonuses, setBonuses] = useState<BonusRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [isNewRegime, setIsNewRegime] = useState(true);

  useEffect(() => {
    void load();
  }, []);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const { data: userData } = await supabase.auth.getUser();
      const user = userData?.user;
      if (!user?.email) throw new Error('User not logged in');

      const { data: emp } = await supabase
        .from('employees')
        .select('*')
        .eq('email', user.email)
        .maybeSingle();

      if (!emp) throw new Error('Employee not found');
      setEmployee(emp as EmployeeRow);

      const { data: bonus } = await supabase
        .from('bonuses')
        .select('*')
        .eq('employee_id', emp.id)
        .order('assigned_at', { ascending: false });

      setBonuses(bonus ?? []);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function refresh() {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }

  // ---------- COMPUTE ----------
  const computed = useMemo(() => {
    const annualGross = Number(employee?.salary ?? 0);
    const bonusTotal = bonuses.reduce((sum, b) => sum + Number(b.amount ?? 0), 0);
    const annualWithBonus = annualGross + bonusTotal;

    // Tax for base salary
    const annualTax = calcAnnualTax(annualGross, isNewRegime);
    const monthlyTax = annualTax / 12;
    const monthlyGross = annualGross / 12;
    const inHand = monthlyGross - monthlyTax;

    // Tax for salary after bonus
    const annualTaxBonus = calcAnnualTax(annualWithBonus, isNewRegime);
    const monthlyTaxBonus = annualTaxBonus / 12;
    const monthlyGrossBonus = annualWithBonus / 12;
    const inHandBonus = monthlyGrossBonus - monthlyTaxBonus;

    return {
      annualGross,
      bonusTotal,
      annualWithBonus,
      annualTax,
      monthlyTax,
      monthlyGross,
      inHand,
      annualTaxBonus,
      monthlyTaxBonus,
      monthlyGrossBonus,
      inHandBonus,
    };
  }, [employee?.salary, bonuses, isNewRegime]);

  if (loading) return <div className="p-6">Loading payroll...</div>;
  if (error) return <div className="p-6 text-red-600">Error: {error}</div>;
  if (!employee) return <div className="p-6">Employee record not found.</div>;

  const fullName = `${employee.first_name} ${employee.last_name}`;

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">{fullName}</h1>
          <p className="text-slate-500 text-sm">
            Current Payroll Summary
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Label htmlFor="regime-toggle" className="text-sm font-medium">
            {isNewRegime ? 'New Regime' : 'Old Regime'}
          </Label>
          <Switch
            id="regime-toggle"
            checked={isNewRegime}
            onCheckedChange={setIsNewRegime}
          />
          <Button
            variant="ghost"
            onClick={() => void refresh()}
            disabled={refreshing}
          >
            <RefreshCw
              className={refreshing ? 'animate-spin' : ''}
              size={16}
            />{' '}
            Refresh
          </Button>
        </div>
      </div>

      {/* Base Salary Section */}
      <Card>
        <CardHeader>
          <CardTitle>
            {isNewRegime ? 'New Tax Regime (FY 2025–26)' : 'Old Tax Regime'}
          </CardTitle>
          <CardDescription>Salary before bonuses</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-lg">
          <div className="flex justify-between">
            <span>Gross Monthly Salary:</span>
            <span>₹ {computed.monthlyGross.toFixed(2)}</span>
          </div>
          <div className="flex justify-between">
            <span>Monthly TDS (Tax):</span>
            <span>₹ {computed.monthlyTax.toFixed(2)}</span>
          </div>
          <hr />
          <div className="flex justify-between font-semibold text-xl">
            <span>In-hand Salary (Per Month):</span>
            <span>₹ {computed.inHand.toFixed(2)}</span>
          </div>
          <div className="text-sm text-slate-500 mt-2">
            Annual Tax Payable: ₹ {computed.annualTax.toFixed(2)}
          </div>
        </CardContent>
      </Card>

      {/* After Bonus Section */}
      <Card>
        <CardHeader>
          <CardTitle>Salary After Bonuses</CardTitle>
          <CardDescription>
            Includes bonuses in total taxable income
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-lg">
          <div className="flex justify-between">
            <span>Total Annual Bonuses:</span>
            <span>₹ {computed.bonusTotal.toFixed(2)}</span>
          </div>
          <div className="flex justify-between">
            <span>Revised Annual Salary (with Bonus):</span>
            <span>₹ {computed.annualWithBonus.toFixed(2)}</span>
          </div>
          <hr />
          <div className="flex justify-between">
            <span>Revised Monthly Tax (TDS):</span>
            <span>₹ {computed.monthlyTaxBonus.toFixed(2)}</span>
          </div>
          <div className="flex justify-between font-semibold text-xl">
            <span>In-hand per Month (after bonus):</span>
            <span>₹ {computed.inHandBonus.toFixed(2)}</span>
          </div>
          <div className="text-sm text-slate-500 mt-2">
            Annual Tax Payable (with Bonus): ₹ {computed.annualTaxBonus.toFixed(2)}
          </div>
        </CardContent>
      </Card>

      {/* Bonuses Breakdown */}
      <Card>
        <CardHeader>
          <CardTitle>
            <Gift className="inline-block mr-2" /> Bonuses Overview
          </CardTitle>
          <CardDescription>Bonus details for this employee</CardDescription>
        </CardHeader>
        <CardContent>
          {bonuses.length === 0 ? (
            <p className="text-sm text-slate-500">No bonuses recorded.</p>
          ) : (
            <div className="space-y-2">
              {bonuses.map((b) => (
                <div
                  key={b.id}
                  className="flex justify-between border-b py-1 text-sm"
                >
                  <span>
                    {b.assigned_at
                      ? new Date(b.assigned_at).toLocaleDateString()
                      : '—'}
                  </span>
                  <span>₹ {b.amount.toFixed(2)}</span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="text-xs text-slate-500">
        * Uses {isNewRegime ? 'New' : 'Old'} Tax Regime for FY 2025–26. Includes ₹
        {isNewRegime ? '75,000' : '50,000'} standard deduction and 4% cess.
        Actual TDS may vary slightly based on allowances, exemptions, or company payroll policy.
      </div>
    </div>
  );
}
