import { RULE_FAMILY_COLORS, COLORS } from '../theme/tokens'

function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section id={id} className="mb-14">
      <h2 className="text-[22px] font-semibold tracking-tight mb-4 pb-3 border-b border-border">{title}</h2>
      {children}
    </section>
  )
}

function NodeCard({ id, name, input, output, file, note }: {
  id: string; name: string; input: string; output: string; file: string; note: string
}) {
  return (
    <div className="border border-border rounded-card p-4">
      <div className="flex items-center gap-2 mb-2">
        <span className="text-[11px] font-mono font-semibold bg-[#1A1A1A] text-white px-2 py-0.5 rounded">{id}</span>
        <span className="font-semibold">{name}</span>
      </div>
      <div className="grid grid-cols-2 gap-2 text-[12px] mb-2">
        <div><span className="text-secondary">Input: </span>{input}</div>
        <div><span className="text-secondary">Output: </span>{output}</div>
      </div>
      <div className="text-[11px] font-mono text-secondary">{file}</div>
      <div className="text-[12px] text-secondary mt-1 italic">{note}</div>
    </div>
  )
}

const OWS_RULES = [
  { code: 'I050', family: 'ISAN', logic: 'Name fuzzy match (≥0.75) + (City OR Country) + DOB exact', fields: 'Name, Place, DOB' },
  { code: 'I040', family: 'ISAN', logic: 'Name fuzzy match + Place + Year-of-birth exact', fields: 'Name, Place, YOB' },
  { code: 'I030', family: 'ISAN', logic: 'Name fuzzy match + Place + DOB within ±2 years', fields: 'Name, Place, DOB Diff' },
  { code: 'I020', family: 'ISAN', logic: 'Name fuzzy match + Place + YOB match + DOB conflict', fields: 'Name, Place, YOB, DOB Diff' },
  { code: 'I010', family: 'ISAN', logic: 'Name fuzzy match + Place (city or country)', fields: 'Name, Place' },
  { code: 'E030', family: 'ESAN', logic: 'Entity name fuzzy match + City + Country (all required)', fields: 'Name, Place' },
  { code: 'E020', family: 'ESAN', logic: 'Entity name fuzzy match + City only', fields: 'Name, Place' },
  { code: 'E010', family: 'ESAN', logic: 'Entity name fuzzy match + Country only', fields: 'Name, Place' },
  { code: 'IR001', family: 'COUNTRY_RISK', logic: 'Customer residency country in high-risk list (AF, IR, KP, SY, IQ…)', fields: 'Residency Country' },
  { code: 'IN001', family: 'COUNTRY_RISK', logic: 'Customer nationality in high-risk country list', fields: 'Nationality' },
  { code: 'IR101', family: 'COUNTRY_RISK', logic: 'Customer city matches CTRP-sanctioned location', fields: 'CTRP City' },
]

const NORM_CASES = [
  {
    case: 'Inter-character spaces',
    example: '"s a l e m" → "salem"',
    step: 'Step 6a — _collapse_inter_char_spaces()',
    nodes: 'OWS, N-02, N-06',
    note: 'Collapses obfuscated city / country names typed with spaces between every letter.',
  },
  {
    case: 'Multiple / extra spaces',
    example: '"New  York" → "New York"',
    step: 'Step 6b — re.sub(\\s+)',
    nodes: 'OWS, N-02, N-06',
    note: 'Any run of whitespace is collapsed to a single space after inter-char pass.',
  },
  {
    case: 'Invisible unicode',
    example: 'zero-width, BOM, soft-hyphen → removed',
    step: 'Step 1 NFKC + Step 2 strip \\u200b…\\ufeff',
    nodes: 'OWS, N-02, N-06',
    note: 'NFKC resolves compatibility characters (ligatures, non-breaking spaces). Step 2 removes invisible control chars.',
  },
  {
    case: 'Diacritics',
    example: '"é" → "e", "ñ" → "n", "ç" → "c"',
    step: 'Step 3b — NFD + strip Mn category',
    nodes: 'OWS, N-02, N-06',
    note: 'German umlauts (ü→ue, ö→oe, ä→ae) are expanded first in Step 3a before diacritic stripping so they round-trip correctly.',
  },
  {
    case: 'Abbreviations',
    example: '"St" → "Street", "Ave" → "Avenue", "Rd" → "Road"',
    step: 'Step 10 — ABBREVIATIONS token map',
    nodes: 'OWS name match, N-02 _lexical_clean(), N-06 street similarity',
    note: 'Covers English, South Asian (ngr→nagar, mkt→market), and Middle Eastern / European street types (rue→street, strasse→street).',
  },
  {
    case: 'Historical city names',
    example: '"Bombay" → "Mumbai", "Calcutta" → "Kolkata", "Peking" → "Beijing"',
    step: 'Step 13 — CITY_ALIASES lookup',
    nodes: 'N-02 _resolve_city(), N-06 address similarity',
    note: '270+ alias pairs across South Asia, East Asia, Middle East, Africa, and Europe. N-03 geocoder then finds the canonical name.',
  },
  {
    case: 'Phonetic name variants',
    example: '"Mohammed" / "Muhammad" / "Mohammad" → "muhammad"',
    step: 'Step 12 — CANONICAL_NAMES token table',
    nodes: 'OWS _check_name_match()',
    note: 'Prevents the same sanctioned individual from evading name fuzzy match by using a transliteration variant.',
  },
  {
    case: 'Compound names (Mc/Mac)',
    example: '"McDonald" → "mac donald", "MacGregor" → "mac gregor"',
    step: 'Step 9 — regex prefix spacing + mc→mac normalisation',
    nodes: 'OWS name match, N-06 address similarity',
    note: '"mc " prefix is further normalised to "mac " so McLeod and MacLeod score 1.0.',
  },
  {
    case: 'Apostrophe fusion',
    example: '"O\'Connor" → "oconnor", "d\'Souza" → "dsouza"',
    step: 'Step 8 — re.sub(apostrophe pattern)',
    nodes: 'OWS name match, N-06 address similarity',
    note: 'Also handles cases where the apostrophe was already stripped upstream ("o connor" → "oconnor").',
  },
  {
    case: 'Non-Latin scripts',
    example: 'NFKC compatibility decomposition + CANONICAL_NAMES transliterations',
    step: 'Step 1 NFKC + Step 12 CANONICAL_NAMES',
    nodes: 'OWS, N-02 COUNTRY_MAP (handles Arabic / Persian country names)',
    note: 'Full non-Latin support relies on transliterated inputs. NFKC handles half-width / full-width forms.',
  },
  {
    case: 'Ordinal numbers',
    example: '"1st" → "first", "2nd" → "second", "No." → "number"',
    step: 'Step 14a — _ORDINALS dict',
    nodes: 'N-06 street / address similarity',
    note: 'Prevents "1st Ave" and "First Avenue" from scoring near 0.',
  },
  {
    case: 'Cardinal numbers (house)',
    example: '"11 Ram St" → "eleven ram street"',
    step: 'Step 14b — _CARDINALS dict (1–20)',
    nodes: 'N-06 street similarity (feature 11)',
    note: 'Key enabler of postal_match and street_similarity features for address-level true positive detection.',
  },
  {
    case: 'Noise tokens',
    example: '"City of London" → "london", "Greater Mumbai" → "mumbai"',
    step: 'Step 11 — NOISE_STOPWORDS from config',
    nodes: 'OWS city/country match, N-02 _lexical_clean(), N-06',
    note: 'Tokens like city, of, the, greater, district, province removed before any comparison.',
  },
  {
    case: 'Token reorder',
    example: '"John Smith" == "Smith John"',
    step: 'Token-set cosine similarity (0.7× weight in name_similarity)',
    nodes: 'OWS name match, N-06 address similarity',
    note: 'Not a normalize_text() step — handled by the TF-IDF / token cosine scorer which is order-independent.',
  },
  {
    case: 'Special chars (hyphen, slash…)',
    example: '"Al-Rashid" → "al rashid"',
    step: 'N-02 _lexical_clean() re.sub([^\\w\\s,.-]) + Step 1 NFKC',
    nodes: 'N-02 full address, OWS via NFKC',
    note: 'Punctuation stripped in _lexical_clean() for addresses; NFKC handles typographic variants in normalize_text().',
  },
  {
    case: 'Mixed case',
    example: '"KABUL" → "kabul", "IRAN" → "iran"',
    step: 'Step 4 — .lower()',
    nodes: 'OWS, N-02, N-06',
    note: 'All strings are lowercased before any comparison. Country ISO codes are uppercased separately after normalisation.',
  },
]

const FEATURES = [
  { name: 'distance_km', type: 'Continuous', range: '0–5000 km', desc: 'Haversine distance between customer and watchlist locations', dir: 'FP', dirNote: 'High distance → false positive' },
  { name: 'distance_norm', type: 'Continuous', range: '0.0–1.0', desc: 'Normalised distance (distance_km / 5000)', dir: 'FP', dirNote: '' },
  { name: 'country_match', type: 'Binary', range: '0 / 1', desc: 'Customer and watchlist in same country', dir: 'TP', dirNote: 'Match → true positive signal' },
  { name: 'city_match', type: 'Binary', range: '0 / 1', desc: 'Customer and watchlist in same city', dir: 'TP', dirNote: '' },
  { name: 'region_match', type: 'Binary', range: '0 / 1', desc: 'Customer and watchlist in same geopolitical region', dir: 'TP', dirNote: '' },
  { name: 'diaspora_probability', type: 'Continuous', range: '0.0–1.0', desc: 'Known migration corridor probability from migration_matrix', dir: 'FP', dirNote: 'High diaspora → common migration → FP' },
  { name: 'ctrp_triggered', type: 'Binary', range: '0 / 1', desc: 'Customer city matches CTRP-sanctioned location', dir: 'TP', dirNote: 'CTRP hit → escalation signal' },
  { name: 'historical_fp_similarity', type: 'Continuous', range: '0.0–1.0', desc: 'k-NN similarity to past false positive cases (N-07). High = past cases all FP', dir: 'FP', dirNote: 'Near 1.0 → strongly pushes toward SUPPRESS' },
  { name: 'address_similarity', type: 'Continuous', range: '0.0–1.0', desc: 'TF-IDF (70%) + Levenshtein (30%) similarity of address strings', dir: 'FP', dirNote: '' },
  { name: 'border_proximity', type: 'Binary', range: '0 / 1', desc: 'Within 100km of national border', dir: 'TP', dirNote: '' },
  { name: 'metro_cluster_match', type: 'Binary', range: '0 / 1', desc: 'Both cities part of the same metro cluster (population > 10M)', dir: 'TP', dirNote: '' },
]

export function AboutPage() {
  return (
    <div className="flex">
      {/* Main content */}
      <div className="flex-1 p-8 max-w-[860px]">

        <div className="mb-10">
          <h1 className="text-[36px] font-bold tracking-tight leading-tight">GEO False Positive Agent</h1>
          <p className="text-secondary text-[16px] mt-2 leading-relaxed">
            An AI-powered sanctions screening system that automatically identifies and suppresses geographic false positives,
            reducing analyst workload while maintaining compliance accuracy.
          </p>
          <div className="flex gap-3 mt-4">
            <span className="bg-[#E8F9EC] text-suppress text-[12px] font-semibold px-3 py-1 rounded-full">AUC 0.9981</span>
            <span className="bg-[#E5F0FF] text-info text-[12px] font-semibold px-3 py-1 rounded-full">11 OWS Rules</span>
            <span className="bg-surface text-secondary text-[12px] font-semibold px-3 py-1 rounded-full">8-Node Pipeline</span>
            <span className="bg-surface text-secondary text-[12px] font-semibold px-3 py-1 rounded-full">XGBoost v2</span>
          </div>
        </div>

        {/* Architecture */}
        <Section id="architecture" title="Architecture">
          <div className="bg-surface rounded-card border border-border p-5 font-mono text-[12px] leading-loose">
            <div className="text-secondary mb-2">Data Flow</div>
            <div className="flex flex-col gap-1">
              {[
                { label: 'Customer Address Change', color: '#0066CC', sub: 'DB polling every 5s — customers table' },
                { label: '↓', color: '#86868B', sub: null },
                { label: 'OWS Engine', color: '#7B4FD4', sub: 'ows/engine.py — 11 rules — pre-filter by name (ILIKE)' },
                { label: '↓ Alerts generated in DB', color: '#86868B', sub: null },
                { label: 'GEO Agent Pipeline', color: '#1A1A1A', sub: 'agents/geo_agent.py — N-02 → N-09' },
                { label: '↓', color: '#86868B', sub: null },
                { label: 'Decision Storage', color: '#30D158', sub: 'alerts.status + historical_cases table' },
              ].map((row, i) => (
                <div key={i} className={row.label === '↓' || row.label.startsWith('↓') ? 'pl-4 text-secondary' : 'flex items-baseline gap-2'}>
                  <span style={{ color: row.color }} className="font-semibold">{row.label}</span>
                  {row.sub && <span className="text-secondary font-normal"> — {row.sub}</span>}
                </div>
              ))}
            </div>
          </div>
          <div className="grid grid-cols-3 gap-4 mt-4 text-[13px]">
            <div className="border border-border rounded-card p-3">
              <div className="font-semibold mb-1" style={{ color: COLORS.suppress }}>Suppress (&lt; 0.30)</div>
              <div className="text-secondary">Auto-resolved. No analyst time required. Stored in historical_cases for future k-NN lookups.</div>
            </div>
            <div className="border border-border rounded-card p-3">
              <div className="font-semibold mb-1" style={{ color: COLORS.review }}>Review (0.30–0.60)</div>
              <div className="text-secondary">Sent to analyst queue. Label (FP/TP) feeds the active learning loop.</div>
            </div>
            <div className="border border-border rounded-card p-3">
              <div className="font-semibold mb-1" style={{ color: COLORS.escalate }}>Escalate (&gt; 0.60)</div>
              <div className="text-secondary">Immediately escalated to compliance team. High-confidence genuine matches.</div>
            </div>
          </div>
        </Section>

        {/* OWS Rules */}
        <Section id="ows-rules" title="OWS Rule Reference">
          {(['ISAN', 'ESAN', 'COUNTRY_RISK'] as const).map((family) => {
            const color = RULE_FAMILY_COLORS[family]
            const rules = OWS_RULES.filter((r) => r.family === family)
            const desc: Record<string, string> = {
              ISAN: 'Individual sanctions matching. Applied against INDIVIDUAL-type watchlist entries. Rules differ by DOB/YOB requirements.',
              ESAN: 'Entity sanctions matching. Applied against ENTITY-type watchlist entries (corporations, organisations).',
              COUNTRY_RISK: 'Geographic risk rules. Do not match against specific watchlist entries — fire based on residency country, nationality, or city location.',
            }

            return (
              <div key={family} className="mb-6">
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-[13px] font-bold" style={{ color }}>{family}</span>
                  <span className="text-[12px] text-secondary">— {desc[family]}</span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-[12px] border border-border rounded-card overflow-hidden">
                    <thead className="bg-surface">
                      <tr>
                        <th className="text-left px-3 py-2 font-semibold text-secondary">Code</th>
                        <th className="text-left px-3 py-2 font-semibold text-secondary">Fields Checked</th>
                        <th className="text-left px-3 py-2 font-semibold text-secondary">Match Logic</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {rules.map((r) => (
                        <tr key={r.code}>
                          <td className="px-3 py-2 font-mono font-semibold" style={{ color }}>{r.code}</td>
                          <td className="px-3 py-2 text-secondary">{r.fields}</td>
                          <td className="px-3 py-2">{r.logic}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="text-[11px] text-secondary mt-2 italic">
                  OWS reports which fields the rule checks, not which specific field triggered the match. This mirrors production Oracle Watchlist Screening behavior.
                </div>
              </div>
            )
          })}
        </Section>

        {/* Pipeline Nodes */}
        <Section id="pipeline" title="GEO Pipeline Nodes">
          <div className="flex flex-col gap-3">
            <NodeCard id="N-02" name="Address Normalisation" input="Raw city, country" output="NormalisedAddress (ISO codes)" file="modules/normalization.py" note="150+ country mappings. Handles aliases, ISO2/3 codes, common misspellings." />
            <NodeCard id="N-03" name="Geocoding" input="Normalised city + country" output="GeoCoordinate (lat, lon, region, population)" file="modules/geocoder.py" note="LRU cache (4096 entries). Fallback to city-only lookup if country not found." />
            <NodeCard id="N-04" name="Distance Calculation" input="Two GeoCoordinate objects" output="DistanceResult (km, norm, category)" file="modules/distance_calc.py" note="Haversine formula. Categories: SAME_CITY (&lt;50km), SAME_REGION (&lt;300km), SAME_COUNTRY (&lt;800km), CROSS_BORDER." />
            <NodeCard id="N-05" name="Geo Rules" input="Normalised addresses, distance, migration data" output="RuleSignals (10 binary/continuous flags)" file="modules/geo_rules.py" note="10 geographic intelligence rules. CTRP lookup, border proximity (100km), metro cluster detection (pop &gt; 10M), diaspora probability." />
            <NodeCard id="N-06" name="Feature Builder" input="All upstream outputs" output="13D feature vector [float]" file="modules/feature_builder.py" note="Address similarity uses full address (street+district+postal). street_similarity (index 11) = street+building fuzzy match. postal_match (index 12) = exact normalised postal code match." />
            <NodeCard id="N-07" name="Historical Case Memory" input="Feature vector, city pair key" output="MemoryResult (hist_fp_similarity, strategy, n_neighbours)" file="modules/case_memory.py" note="Dual-strategy k-NN (k=20). Vector similarity (60%) + exact city-pair matching (40%). Temporal isolation prevents data leakage." />
            <NodeCard id="N-08" name="XGBoost Prediction" input="13D feature vector" output="geo_match_probability (0.0–1.0)" file="models/xgboost_geo_model.pkl" note="200 estimators, max_depth=6, learning_rate=0.05. Trained on 13D synthetic dataset. AUC 0.9997 on test set." />
            <NodeCard id="N-09" name="Decision Engine" input="geo_match_probability, feature vector" output="GeoDecision (signal, action, explanation, SHAP)" file="modules/decision_engine.py" note="Three-tier threshold policy: &lt;0.30 suppress, 0.30–0.60 review, &gt;0.60 escalate. SHAP explanations generated per decision." />
          </div>
        </Section>

        {/* String Normalisation */}
        <Section id="normalisation" title="String Normalisation Pipeline">
          <p className="text-[13px] text-secondary mb-4">
            All strings pass through <span className="font-mono">normalize_text()</span> (<span className="font-mono text-[11px]">utils/string_similarity.py</span>) before any comparison.
            The same 14-step function fires at three entry points: the OWS engine (name / city / country matching),
            N-02 <span className="font-mono text-[11px]">_resolve_city()</span>, and the N-01 address helpers that feed N-06 feature computation.
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-[12px] border border-border rounded-card overflow-hidden">
              <thead className="bg-surface">
                <tr>
                  <th className="text-left px-3 py-2 font-semibold text-secondary w-[160px]">Case</th>
                  <th className="text-left px-3 py-2 font-semibold text-secondary w-[200px]">Example</th>
                  <th className="text-left px-3 py-2 font-semibold text-secondary">Step / Mechanism</th>
                  <th className="text-left px-3 py-2 font-semibold text-secondary w-[120px]">Active In</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {NORM_CASES.map((n) => (
                  <tr key={n.case} className="align-top">
                    <td className="px-3 py-2 font-semibold">{n.case}</td>
                    <td className="px-3 py-2 font-mono text-[11px] text-secondary">{n.example}</td>
                    <td className="px-3 py-2">
                      <div className="font-mono text-[11px] text-secondary mb-0.5">{n.step}</div>
                      <div className="text-[11px] text-secondary italic">{n.note}</div>
                    </td>
                    <td className="px-3 py-2 text-[11px] text-secondary">{n.nodes}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>

        {/* Feature Vector */}
        <Section id="features" title="Feature Vector Reference">
          <div className="overflow-x-auto">
            <table className="w-full text-[12px] border border-border rounded-card overflow-hidden">
              <thead className="bg-surface">
                <tr>
                  <th className="text-left px-3 py-2 font-semibold text-secondary">#</th>
                  <th className="text-left px-3 py-2 font-semibold text-secondary">Feature</th>
                  <th className="text-left px-3 py-2 font-semibold text-secondary">Type</th>
                  <th className="text-left px-3 py-2 font-semibold text-secondary">Range</th>
                  <th className="text-left px-3 py-2 font-semibold text-secondary">Description</th>
                  <th className="text-left px-3 py-2 font-semibold text-secondary">Signal</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {FEATURES.map((f, i) => (
                  <tr key={f.name}>
                    <td className="px-3 py-2 font-mono text-secondary">{i}</td>
                    <td className="px-3 py-2 font-mono font-semibold text-[11px]">{f.name}</td>
                    <td className="px-3 py-2 text-secondary">{f.type}</td>
                    <td className="px-3 py-2 font-mono text-secondary">{f.range}</td>
                    <td className="px-3 py-2">{f.desc}</td>
                    <td className="px-3 py-2">
                      <span
                        className="text-[10px] font-semibold px-1.5 py-0.5 rounded"
                        style={{
                          color: f.dir === 'FP' ? COLORS.suppress : COLORS.escalate,
                          background: f.dir === 'FP' ? '#E8F9EC' : '#FFEBE9',
                        }}
                      >
                        {f.dir === 'FP' ? '→ FP' : '→ TP'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>

        {/* Training */}
        <Section id="training" title="Model Training">
          <div className="grid grid-cols-2 gap-4">
            <div className="bg-surface rounded-card border border-border p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-secondary mb-3">XGBoost Parameters</div>
              <div className="space-y-1 text-[13px] font-mono">
                <div><span className="text-secondary">n_estimators:</span> 200</div>
                <div><span className="text-secondary">max_depth:</span> 6</div>
                <div><span className="text-secondary">learning_rate:</span> 0.05</div>
                <div><span className="text-secondary">AUC (test set):</span> <span className="font-bold text-suppress">0.9981</span></div>
              </div>
            </div>
            <div className="bg-surface rounded-card border border-border p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-secondary mb-3">Decision Thresholds</div>
              <div className="space-y-2">
                {[
                  { label: '< 0.30', action: 'AUTO SUPPRESS', color: COLORS.suppress },
                  { label: '0.30 – 0.60', action: 'ANALYST REVIEW', color: COLORS.review },
                  { label: '> 0.60', action: 'ESCALATE', color: COLORS.escalate },
                ].map(({ label, action, color }) => (
                  <div key={label} className="flex items-center justify-between">
                    <span className="font-mono text-[13px]">{label}</span>
                    <span className="text-[11px] font-semibold px-2 py-0.5 rounded" style={{ color, background: `${color}18` }}>
                      {action}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="mt-4 text-[12px] text-secondary bg-surface rounded-card p-3 border border-border">
            <strong>Active Learning:</strong> Analyst labels (FP=0, TP=1) stored in <span className="font-mono">historical_cases.analyst_label</span>.
            Run <span className="font-mono bg-white border border-border px-1 py-0.5 rounded">python upgrade_and_retrain.py</span> to retrain on accumulated labelled data.
            The k-NN memory (N-07) benefits from labelled cases immediately without retraining.
          </div>
        </Section>

      </div>

      {/* Sticky TOC */}
      <div className="w-48 shrink-0 py-8 pr-6 hidden xl:block">
        <div className="sticky top-8">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-secondary mb-3">On This Page</div>
          <nav className="flex flex-col gap-1">
            {[
              { id: 'architecture', label: 'Architecture' },
              { id: 'ows-rules', label: 'OWS Rules' },
              { id: 'pipeline', label: 'Pipeline Nodes' },
              { id: 'normalisation', label: 'Normalisation' },
              { id: 'features', label: 'Feature Vector' },
              { id: 'training', label: 'Training' },
            ].map(({ id, label }) => (
              <a
                key={id}
                href={`#${id}`}
                className="text-[12px] text-secondary hover:text-primary py-0.5"
              >
                {label}
              </a>
            ))}
          </nav>
        </div>
      </div>
    </div>
  )
}
