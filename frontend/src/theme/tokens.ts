export const COLORS = {
  suppress: '#30D158',
  review: '#FF9F0A',
  escalate: '#FF3B30',
  info: '#0066CC',
  surface: '#F5F5F7',
  border: '#E5E5E5',
  secondary: '#86868B',
  primary: '#1A1A1A',
  white: '#FFFFFF',
} as const

export const STATUS_COLORS: Record<string, string> = {
  SUPPRESSED: COLORS.suppress,
  REVIEW: COLORS.review,
  ESCALATED: COLORS.escalate,
  NEW: COLORS.info,
}

export const STATUS_BG: Record<string, string> = {
  SUPPRESSED: '#E8F9EC',
  REVIEW: '#FFF4E5',
  ESCALATED: '#FFEBE9',
  NEW: '#E5F0FF',
}

export const RULE_FAMILY_COLORS: Record<string, string> = {
  ISAN: '#0066CC',
  ESAN: '#7B4FD4',
  COUNTRY_RISK: '#FF3B30',
  UNKNOWN: '#86868B',
}

export const FEATURE_NAMES = [
  'distance_km',
  'distance_norm',
  'country_match',
  'city_match',
  'region_match',
  'diaspora_probability',
  'ctrp_triggered',
  'historical_fp_similarity',
  'address_similarity',
  'border_proximity',
  'metro_cluster_match',
  'street_similarity',
  'postal_match',
] as const

export const FEATURE_LABELS: Record<string, string> = {
  distance_km: 'Distance',
  distance_norm: 'Dist. Norm',
  country_match: 'Country Match',
  city_match: 'City Match',
  region_match: 'Region Match',
  diaspora_probability: 'Diaspora',
  ctrp_triggered: 'CTRP Hit',
  historical_fp_similarity: 'Historical FP',
  address_similarity: 'Addr. Similarity',
  border_proximity: 'Border Proximity',
  metro_cluster_match: 'Metro Cluster',
  street_similarity: 'Street Similarity',
  postal_match: 'Postal Match',
}

export const RULE_DESCRIPTIONS: Record<string, string> = {
  I050: 'Name + Place + DOB',
  I040: 'Name + Place + YOB',
  I030: 'Name + Place + DOB tolerance',
  I020: 'Name + Place + YOB conflict',
  I010: 'Name + Place',
  E030: 'Entity Name + City + Country',
  E020: 'Entity Name + City',
  E010: 'Entity Name + Country',
  IR001: 'Residency country risk',
  IN001: 'Nationality country risk',
  IR101: 'CTRP city risk',
}

export const SIGNAL_LABELS: Record<string, string> = {
  GEO_MISMATCH: 'FALSE POSITIVE',
  UNCERTAIN: 'UNCERTAIN',
  GEO_MATCH: 'TRUE MATCH',
}

export const SIGNAL_COLORS: Record<string, string> = {
  GEO_MISMATCH: COLORS.suppress,
  UNCERTAIN: COLORS.review,
  GEO_MATCH: COLORS.escalate,
}
