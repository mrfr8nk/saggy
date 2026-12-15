export type FeatureKey = "chat" | "image" | "pdf" | "mock" | "voice";
export interface Usage { limit: number | null; left: number | null; per: "day" | "month" }
export interface User {
  phone: string; name: string; email: string; school: string; level_type: string; level_label: string; grade: string;
  plan: string; price: number; expires: string; credits: number; bonus: { chats: number; images: number; pdfs: number };
  usage: Record<FeatureKey, Usage>; referral_code: string; referrals: number; builder: boolean; owner: boolean; unlimited: boolean; uploads_approved: number;
}
export interface PlanInfo { name: string; price: number; credits: number; builder: boolean; limits: Record<FeatureKey, { n: number | null; per: "day" | "month" }> }
export interface Level { key: string; label: string; grades: string[] }
export interface Config { name: string; tagline: string; creator: string; partner: string; site: string; channel: string; levels: Level[]; paynow: boolean; manual: { ecocash: string; name: string }; plans: PlanInfo[] }
export interface Notice { text: string; ts: number; link?: string }
export interface JobFile { name: string; index: number; kind: "pdf" | "image" | "audio" | "file" }
export interface Job { id: string; status: "running" | "done" | "error"; progress: string; error: string; text: string; files: JobFile[] }
export interface Material { id: number; title: string; category: string; level: string; grade: string; subject: string; year: string; paper: string; board: string; downloads: number }
export interface QuizQ { question: string; options: string[]; answer: number; explanation: string }
