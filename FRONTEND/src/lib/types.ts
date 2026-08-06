export interface User {
  id: string;
  email: string;
  orgId: string;
}

export interface Org {
  id: string;
  name: string;
  monthlyRunsLimit: number;
  monthlyRunsUsed: number;
}

export interface Brand {
  id: string;
  name: string;
  domain: string;
  logoUrl: string | null;
  isOwner: boolean;
  onboarded: boolean;
}

export interface Me {
  user: User;
  org: Org;
  brands: Brand[];
  setupComplete: boolean;
}

export interface SuggestedTopic {
  name: string;
  prompts: string[];
}

/** Grounds the citation judge only -- never used to write tracked prompts,
 *  which stay user-authored in the Topics & Prompts editor. */
export interface CompanyProfile {
  summary: string;
  sourceUrls: string[];
  isFallback: boolean;
  generatedAt: string;
}

export interface RunRef {
  runId: string;
  kind: "analysis" | "audit";
  status: string;
  estimatedSeconds: number;
}

export interface RunStatus {
  runId: string;
  kind: string;
  status: string;
  completed: number;
  total: number;
  percent: number;
  /** Why a failed run failed (e.g. missing OPENROUTER_API_KEY). Null while healthy. */
  error?: string | null;
}

export interface FirstRunResult {
  analysis: RunRef | null;
  audit: RunRef | null;
}

// ── GEO Audit ────────────────────────────────────────────────────────────────

export interface AuditRun {
  runId: string;
  status: string;
  crawlStatus: string;
  estimatedSeconds: number;
  totalSteps: number;
  completedSteps: number;
  /** Set when this trigger also queued an AI Visibility run (the brand had
   *  active prompts) -- see BACKEND's trigger_audit_crawl. Null if the brand
   *  has no prompts configured yet. */
  analysisRunId: string | null;
}

export interface CrawledPage {
  id: string;
  url: string;
  finalUrl: string;
  pageType: string;
  statusCode: number;
  loadTimeMs: number;
  isHttps: boolean;
  title: string;
  metaDesc: string;
  wordCount: number;
  h1Count: number;
  h2Count: number;
  hasAuthor: boolean;
  hasDate: boolean;
  hasStatistics: boolean;
  hasExtLinks: boolean;
  hasSchemaOrg: boolean;
  schemaTypes: string[];
  canonicalUrl: string | null;
  rawText: string;
  error: string | null;
  citability: Citability;
}

// ── Per-page citability ──────────────────────────────────────────────────────

export interface CitabilityComponent {
  key: string;
  label: string;
  points: number;
  max: number;
  ok: boolean;
}

export interface Citability {
  score: number;
  band: "critical" | "weak" | "fair" | "strong";
  components: CitabilityComponent[];
}

// ── GEO Audit scorecard ──────────────────────────────────────────────────────

export type DimensionSeverity = "good" | "fair" | "critical";

export interface ScoreDimension {
  key: string;
  label: string;
  weight: number;
  status: "scored" | "pending";
  score: number | null;
  summary: string;
  pendingReason: string | null;
  severity: DimensionSeverity | null;
}

export interface ScoreFinding {
  severity: "high" | "medium" | "low" | "good";
  dimension: string;
  title: string;
  detail: string;
  affected: number;
  affectedUrls: string[];
}

export interface ScoreAction {
  priority: number;
  title: string;
  detail: string;
  dimension: string;
}

export type PlatformReadinessStatus = "blocked" | "not_ready" | "partial" | "ready";

export interface PlatformReadinessRow {
  platform: string;
  label: string;
  status: PlatformReadinessStatus;
  reason: string;
}

export type Grade = "A" | "B" | "C" | "D" | "F";

export interface Scorecard {
  overall: number;
  grade: Grade;
  gradeLabel: string;
  gradeColor: string;
  scoredWeight: number;
  pagesTotal: number;
  pagesOk: number;
  thingsToFix: number;
  narrative: string;
  nextGrade: Grade | null;
  pointsToNext: number;
  gradeProgress: number;
  laggingDimensions: string[];
  platformReadiness: PlatformReadinessRow[];
  dimensions: ScoreDimension[];
  findings: ScoreFinding[];
  actions: ScoreAction[];
}

// ── Supplementary report: duplicates + generated fix artifacts ────────────────

export interface DuplicateMember {
  pageId: string;
  url: string;
  title: string;
}

export interface DuplicateCluster {
  similarity: number;
  pages: DuplicateMember[];
}

export interface FixArtifact {
  id: string;
  title: string;
  description: string;
  language: "json" | "text";
  content: string;
  reason: string;
}

export interface AuditReport {
  duplicates: DuplicateCluster[];
  artifacts: FixArtifact[];
}

// ── Action Plan tab ──────────────────────────────────────────────────────────

export type TaskPriority = "HIGH" | "MEDIUM" | "LOW";
export type TaskStatus = "to_do" | "in_progress" | "done";
export type Team = "eng" | "content_team";

export interface ActionTask {
  id: string;
  title: string;
  detail: string;
  dimension: string;
  priority: TaskPriority;
  effortHours: number;
  scoreGain: number;
  team: Team;
  status: TaskStatus;
  affectedUrls: string[];
  affectedPlatforms: string[];
}

export interface ActionPlanGroup {
  team: Team;
  completionPercent: number;
  tasks: ActionTask[];
}

// ── History tab ──────────────────────────────────────────────────────────────

export interface HistoryDimension {
  key: string;
  label: string;
  score: number | null;
  status: "scored" | "pending";
  severity: DimensionSeverity | null;
}

export interface HistoryRow {
  runId: string;
  triggeredAt: string;
  overallScore: number;
  grade: Grade;
  gradeColor: string;
  delta: number | null;
  dimensions: HistoryDimension[];
  isLatest: boolean;
}

export interface AuditHistory {
  brandId: string;
  rows: HistoryRow[];
}

export interface ActionPlan {
  runId: string;
  openTasks: number;
  totalEffortHours: number;
  potentialScoreGain: number;
  projectedScore: number;
  doneTasks: number;
  totalTasks: number;
  teamCounts: Record<string, number>;
  startHere: ActionTask[];
  groups: ActionPlanGroup[];
}

// ── Module A: AI Visibility ─────────────────────────────────────────────────

// Visibility Score and Share of Voice differ only in the denominator -- see
// PRD § Data Derivation and services/visibility.py's _metric_value.
export type VisibilityMetric = "visibility" | "share_of_voice";
export type TrendGroupBy = "competitors" | "platforms";

export interface PlatformMeta {
  key: string;
  label: string;
  /** Google AI Overviews has no public API, so it is never queried. */
  available: boolean;
  note?: string;
  executions: number;
}

export interface MatrixCell {
  value: number;      // % under the selected metric
  mentions: number;
  executions: number;
}

export interface CompetitorRow {
  brand: string;
  domain?: string;
  isOwner: boolean;
  visibility: number;   // % — always the Visibility Score, metric-independent
  overall: number;      // % under the selected metric, across all platforms
  mentions: number;
  cells: Record<string, MatrixCell>;
}

export interface CompetitorsOverview {
  period: number;
  metric: VisibilityMetric;
  totalExecutions: number;
  platforms: PlatformMeta[];
  rows: CompetitorRow[];
}

export interface ShareOfVoiceRow {
  brand: string;
  domain?: string;
  isOwner: boolean;
  mentions: number;
  shareOfVoice: number; // %
  rank: number;
}

export interface ShareOfVoice {
  period: number;
  totalExecutions: number;
  totalMentions: number;
  yourRank: number | null;
  yourShare: number;
  brandCount: number;
  rows: ShareOfVoiceRow[];
}

export interface TrendPoint {
  date: string;
  visibility: number;
  total: number;
}

export interface TrendSeriesPoint {
  date: string;
  value: number;
}

export interface TrendSeries {
  key: string;
  label: string;
  isOwner: boolean;
  points: TrendSeriesPoint[];
  value: number;
  /** null when there is no preceding period to compare against. */
  delta: number | null;
}

export interface VisibilityTrends {
  period: number;
  groupBy: TrendGroupBy;
  metric: VisibilityMetric;
  dates: string[];
  series: TrendSeries[];
  /** Tracked brands omitted from the chart to keep it readable. */
  truncated: number;
  totalExecutions: number;
  points: TrendPoint[];
}

export type CitationCategory = "owned" | "competitor" | "earned" | "social";

/** Content types the parser actually emits (PRD § Content Type filter). */
export type CitedContentType = "website" | "blog" | "news" | "document" | "video" | "social_post";

export interface CitedUrlRef {
  url: string;
  domain: string;
  type: string;
  citationCategory: CitationCategory;
  isPrimaryMention: boolean;
  /** Cited, but not adjacent to the brand name in the answer. */
  isContextMention: boolean;
}

export interface CitationEntry extends CitedUrlRef {
  platform: string;
  promptId: string;
  executedAt: string;
}

export interface CitationList {
  period: number;
  filter: string | null;
  rows: CitationEntry[];
}

/** The Citation tab's filter bar state — one object drives all seven sections. */
export interface CitationFilterState {
  citationTypes: CitationCategory[];
  contentTypes: CitedContentType[];
  topics: string[];
  platforms: string[];
}

export interface CitationSharePoint {
  date: string;
  value: number;
}

export interface CitationShare {
  period: number;
  domain: string;
  value: number;
  citations: number;
  totalCitations: number;
  /** null when there is no preceding period to compare against. */
  delta: number | null;
  previousValue: number | null;
  current: CitationSharePoint[];
  previous: CitationSharePoint[];
}

export interface CitationRankRow {
  rank: number;
  domain: string;
  citations: number;
  share: number;
  delta: number | null;
  isOwned: boolean;
}

export interface CitationRank {
  period: number;
  domain: string;
  rank: number | null;
  share: number;
  delta: number | null;
  domainCount: number;
  rows: CitationRankRow[];
}

export interface CitationCategoryCount {
  category: CitationCategory;
  count: number;
  percent: number;
}

export interface CitationCategories {
  period: number;
  total: number;
  categories: CitationCategoryCount[];
}

export interface CitationDomainRow {
  rank: number;
  domain: string;
  citations: number;
  contextMentions: number;
  primaryMentions: number;
  category: CitationCategory;
  type: string;
  lastCitedAt: string | null;
  sampleUrl: string;
  share: number;
  delta: number | null;
  isOwned: boolean;
}

export type DomainSort = "recent" | "context" | "primary";

export interface TopCitationDomains {
  period: number;
  sortBy: DomainSort;
  search: string;
  totalCitations: number;
  rows: CitationDomainRow[];
  page: number;
  perPage: number;
  total: number;
  totalPages: number;
}

export interface MissedCoverageRow {
  url: string;
  domain: string;
  type: string;
  title: string;
  citations: number;
  platforms: string[];
}

export interface MissedCoverage {
  period: number;
  rows: MissedCoverageRow[];
}

export interface PromptMoverRow {
  promptId: string;
  text: string;
  previousVisibility: number;
  currentVisibility: number;
  delta: number;
}

export interface TopPromptMovers {
  period: number;
  threshold: number;
  rows: PromptMoverRow[];
}

export interface SentimentRow {
  brand: string;
  isOwner: boolean;
  positive: number;
  neutral: number;
  negative: number;
  total: number;
}

export interface SentimentSummary {
  enabled: boolean;
  period: number;
  rows: SentimentRow[];
  counts: Record<string, number>;
  disabledReason?: string;
}

export interface PromptListItem {
  id: string;
  topicId: string;
  text: string;
  status: string;
}

export type PromptTrend = "up" | "down" | "stable";

/** PRD § Execution History Table. "brand_and_competitors" is derived at read
 *  time — the parser only stores the first three. */
export type ExecutionStatus =
  | "mentioned" | "brand_and_competitors" | "competitors_only" | "not_mentioned" | "error";

export interface PromptOverviewRow {
  id: string;
  topicId: string;
  text: string;
  status: string;
  visibility: number;
  executions: number;
  mentions: number;
  mentionRate: number;
  trend: PromptTrend;
  topEngine: string | null;
  /** "bad" below 10% visibility, per the PRD's badge rule. */
  health: "bad" | "good";
  /** Branded prompts are excluded from the AI Citation score. */
  branded: boolean;
}

export interface PromptTopicGroup {
  id: string;
  name: string;
  status: string;
  visibility: number;
  executions: number;
  promptCount: number;
  prompts: PromptOverviewRow[];
}

export interface PromptsOverview {
  period: number;
  topics: PromptTopicGroup[];
}

export interface PromptExecutionDetail {
  platform: string;
  status: ExecutionStatus;
  competitors: string[];
  sentiment: string | null;
  citedUrls: CitedUrlRef[];
  rawResponse: string;
  executedAt: string;
}

export interface PromptDetail {
  id: string;
  text: string;
  status: "active" | "paused" | "archived";
  topicId: string;
  topicName: string;
  branded: boolean;
  visibility: number;
  executions: number;
  mentions: number;
  mentionRate: number;
  trend: PromptTrend;
  topEngine: string | null;
  dailyVisibility: { date: string; value: number; total: number }[];
  mentionRateByEngine: { platform: string; mentionRate: number; executions: number }[];
  history: PromptExecutionDetail[];
}

// ── Topics & prompts editor ─────────────────────────────────────────────────

export interface TopicPrompt {
  id: string;
  text: string;
  status: string;
}

export interface Topic {
  id: string;
  name: string;
  status: string;
  prompts: TopicPrompt[];
}

// Request payloads -- ids are optional so the editor can add new
// topics/prompts (omitted id) alongside edits to existing ones (id present).
// Any existing topic/prompt whose id is omitted from the payload gets
// archived server-side, never deleted -- see BACKEND/app/services/__init__.py's
// save_topics.
export interface PromptUpsert {
  id?: string;
  text: string;
}

export interface TopicUpsert {
  id?: string;
  name: string;
  prompts: PromptUpsert[];
}

export interface TopicsSavePayload {
  topics: TopicUpsert[];
}

// ── Brand Authority tab ──────────────────────────────────────────────────────

export interface AuthorityFinding {
  severity: "high" | "medium" | "low" | "good";
  title: string;
  detail: string;
}

export interface AuthoritySourceDomain {
  domain: string;
  urls: string[];
  platforms: string[];
  /** Surfaced on a prompt that named no brand — the stronger signal. */
  unbranded: boolean;
  /** "text" = we read the page and found the name; "url" = the site blocked
   *  our fetch but the URL is a brand-slug profile page. */
  verifiedBy: "text" | "url";
  weight: number;
}

export interface AuthorityTier {
  key: string;
  label: string;
  weight: number;
  target: number;
  domainCount: number;
  effectiveCount: number;
  points: number;
  domains: AuthoritySourceDomain[];
}

export interface AuthorityRejected {
  url: string;
  domain: string;
  reason: string;
}

export interface AuthorityEvidence {
  tiers: AuthorityTier[];
  /** Everything looked at but not counted, with why — makes the score auditable. */
  rejected: AuthorityRejected[];
  citedUrlCount: number;
  verifiedDomainCount: number;
  proxySummary: string;
  /** Your score on the competitor table's axis (unbranded prompts only). */
  comparableScore: number;
}

export interface CompetitorAuthorityRow {
  name: string;
  domain: string;
  isOwner: boolean;
  score: number | null;
  providerLabel: string | null;
}

export interface BrandAuthorityDetail {
  domain: string;
  status: "scored" | "pending";
  score: number | null;
  provider: string | null;
  providerLabel: string | null;
  summary: string | null;
  findings: AuthorityFinding[];
  evidence: AuthorityEvidence | null;
  competitors: CompetitorAuthorityRow[];
}
