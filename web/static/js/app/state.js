// Shared app state: the signed-in student, the exam they are working on, their goal.
"use strict";
import { get } from "./api.js";

export const EXAMS = {
  sat_math: { goal: "sat", short: "SAT", name: "SAT Math", long: "SAT Math (digital SAT)", sub: "Algebra, Advanced Math, Data, Geometry & Trig" },
  gre_quant: { goal: "gre", short: "GRE", name: "GRE Quant", long: "GRE Quantitative Reasoning", sub: "Arithmetic, Algebra, Geometry, Data Analysis" },
  gmat_quant: { goal: "gmat", short: "GMAT", name: "GMAT Quant", long: "GMAT Quantitative Reasoning", sub: "Algebra, Arithmetic, word problems" },
};
export const GOAL_TO_CART = { sat: "sat_math", gre: "gre_quant", gmat: "gmat_quant" };

export const state = {
  me: null,
  goal: null,
  scales: {},
  get exam() {
    const e = (this.me && this.me.exam) || localStorage.getItem("pz_exam");
    return EXAMS[e] ? e : "sat_math";
  },
  get firstName() {
    const n = (this.me && this.me.name || "").trim();
    return n ? n.split(/\s+/)[0] : "";
  },
  get paid() { return Boolean(this.me && this.me.entitlement && this.me.entitlement.plan !== "free"); },
};

export async function loadMe() {
  state.me = await get("/v1/me");
  if (state.me.exam && EXAMS[state.me.exam]) localStorage.setItem("pz_exam", state.me.exam);
  return state.me;
}
export async function loadGoal() {
  const g = await get("/v1/goals");
  state.goal = g.goal;
  state.scales = g.exams || {};
  return g;
}
/** Onboarding is needed until the student has an exam, an age, accepted terms and a goal. */
export function needsOnboarding() {
  const me = state.me;
  if (!me) return true;
  if (me.birth_year == null) return true;
  if (me.legal && me.legal.required && me.legal.required.length) return true;
  if (!state.goal) return true;
  return false;
}
