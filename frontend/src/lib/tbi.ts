import type { Product } from "@/types/inventory";

/**
 * Published TBI product, grade and company reference data.
 * Source: thirupathybright.com (product pages, steel grades, certifications, about us).
 * No availability, certification or capability is invented here.
 */

export const TBI_BRAND = {
  name: "Thirupathy Bright Industries",
  shortName: "TBI",
  tagline: "Bright & Black Steel Bars · Since 1996",
  plantImage: "/images/tbi/slide-1.jpeg",
  barsImage: "/images/tbi/slide-2.jpeg",
  lineImage: "/images/tbi/slide-3.jpeg",
  works: "Gummidipoondi, Tamil Nadu, India",
  phone: "+91 4344 278 000",
  contactPage: "https://thirupathybright.com/contact.html",
  site: "https://thirupathybright.com/",
} as const;

export const TBI_CREDENTIALS = [
  { label: "Manufacturing since", value: "1996" },
  { label: "Installed capacity", value: "18,000 TPA" },
  { label: "Customers served", value: "280+" },
  { label: "Certifications", value: "IATF 16949 · ISO 14001:2015 · MSME ZED Silver" },
] as const;

export const TBI_CERTIFICATIONS = ["IATF 16949", "ISO 14001:2015", "MSME ZED Silver"] as const;

export type ShapeId = "Round Bars" | "Square Bars" | "Hexagon Bars" | "Flat Bars" | "Custom Profiles";
export type FinishId = "Bright (Cold Drawn)" | "Black (Hot Rolled)";

export interface ShapeSpec {
  id: ShapeId;
  title: string;
  short: string;
  image: string;
  description: string;
  brightRange: string | null;
  blackRange: string | null;
}

export const SHAPES: ShapeSpec[] = [
  {
    id: "Round Bars",
    title: "Round Bars",
    short: "Round",
    image: "/images/tbi/circle.jpeg",
    description: "Round bar manufactured in bright and black finishes across the published size ranges.",
    brightRange: "3 – 101.6 mm",
    blackRange: "5.5 – 200 mm",
  },
  {
    id: "Square Bars",
    title: "Square Bars",
    short: "Square",
    image: "/images/tbi/square.jpeg",
    description: "Square bar manufactured in bright and black finishes across the published size ranges.",
    brightRange: "4.75 – 78.5 mm",
    blackRange: "10 – 250 mm",
  },
  {
    id: "Hexagon Bars",
    title: "Hexagon Bars",
    short: "Hexagon",
    image: "/images/tbi/hexagon.jpeg",
    description: "Hexagon bar manufactured in bright finish across the published size range.",
    brightRange: "8 – 100 mm AF",
    blackRange: null,
  },
  {
    id: "Flat Bars",
    title: "Flat Bars",
    short: "Flat",
    image: "/images/tbi/flat.jpeg",
    description: "Flat bar manufactured in bright and black finishes across the published size ranges.",
    brightRange: "12×5 – 150×50 mm (W×T)",
    blackRange: "20×6 – 350×80 mm (W×T)",
  },
  {
    id: "Custom Profiles",
    title: "Custom Profiles",
    short: "Custom",
    image: "/images/tbi/custom.jpeg",
    description: "Custom profiles can be evaluated against customer drawings, MOQ and production feasibility.",
    brightRange: null,
    blackRange: null,
  },
];

export const SHAPE_MAP: Record<string, ShapeSpec> = Object.fromEntries(
  SHAPES.map((s) => [s.id, s])
);

export const FINISHES: FinishId[] = ["Bright (Cold Drawn)", "Black (Hot Rolled)"];

export interface GradeCategory {
  id: string;
  title: string;
  description: string;
  standards: { IS: string; EN: string; DIN: string; "AISI/SAE": string; JIS: string };
}

/** Exact grade cross-reference published on thirupathybright.com/steel-grades.html */
export const GRADE_CATEGORIES: GradeCategory[] = [
  {
    id: "Mild Steel",
    title: "Mild Steel",
    description: "General-purpose engineering steel grades.",
    standards: {
      IS: "IS 2062, IS 2830, IS 2831, 15C8, 20C8, 25C9, 110, C20, 10C4, C1.I, C1.II",
      EN: "EN 3A, EN 3B, EN 3C, EN 3D, EN 32B",
      DIN: "C-10, C-15, C-22",
      "AISI/SAE": "1010, 1015, 1018, 1020, 1025, ASTM A 105",
      JIS: "S10C, S15C, S20C",
    },
  },
  {
    id: "Medium Carbon Steel",
    title: "Medium Carbon Steel",
    description: "Engineering grades for components requiring higher strength and wear resistance.",
    standards: {
      IS: "30C8, 35C8, 45C8, 55C8, C1-III, C1-IIIA, C1-IV, C1-V, C30, C40, C45, C55Mn75",
      EN: "EN 8, EN 8A, EN 8D, EN 9",
      DIN: "CK-35, CK-45, CK-55, CK-60",
      "AISI/SAE": "1030, 1035, 1040, 1045, 1050, 1055, 1060",
      JIS: "S30C, S35C, S40C, S45C, S50C, S55C",
    },
  },
  {
    id: "Spring Steel",
    title: "Spring Steel",
    description: "High-strength grades designed for resilience and demanding applications.",
    standards: {
      IS: "55Si7, 60Si7",
      EN: "EN 42, EN 42J, EN 45, EN 45A, EN 47",
      DIN: "55Si7, 55Cr3",
      "AISI/SAE": "5155, 5160, 9260",
      JIS: "SUP3, SUP9, SUP9A, SUP10",
    },
  },
  {
    id: "Carbon Manganese Steel",
    title: "Carbon Manganese Steel",
    description: "Grades suitable for engineering components requiring strength and durability.",
    standards: {
      IS: "20C15, 27C15, 37C15, C18HMn",
      EN: "EN 15, EN 15B",
      DIN: "ST 52.3",
      "AISI/SAE": "1524, 1536, 1541",
      JIS: "SMn438H",
    },
  },
  {
    id: "Chrome Manganese Steel",
    title: "Chrome Manganese Steel",
    description: "Alloyed grades used for applications requiring enhanced mechanical properties.",
    standards: {
      IS: "17Mn1Cr95, 20MnCr1",
      EN: "—",
      DIN: "16MnCr5, 20MnCr5",
      "AISI/SAE": "—",
      JIS: "—",
    },
  },
  {
    id: "Free Cutting Steel",
    title: "Free Cutting Steel",
    description: "Machining-friendly grades suitable for high-volume component production.",
    standards: {
      IS: "11C10S25, 40C10S18",
      EN: "EN 1A, EN 1A(L), EN 8M, EN 15AM",
      DIN: "9SMn28",
      "AISI/SAE": "1213, 1214, 12L14",
      JIS: "—",
    },
  },
  {
    id: "High Tensile Strength Steel",
    title: "High Tensile Strength Steel",
    description: "High-strength grades for specialised engineering applications.",
    standards: {
      IS: "As per requirement",
      EN: "As per requirement",
      DIN: "As per requirement",
      "AISI/SAE": "As per requirement",
      JIS: "As per requirement",
    },
  },
];

export const PROCESSING_CAPABILITIES = [
  "Cold drawing",
  "Peeling",
  "Centreless grinding",
  "Cutting",
  "Chamfering",
  "Quality inspection",
] as const;

export const QUALITY_FACILITIES = [
  "Spectrometer",
  "PMI",
  "Brinell Hardness Testing",
  "Rockwell Hardness Testing",
  "UTM",
  "MPI Testing — With Error Proofing",
  "Ultrasonic Testing",
] as const;

export interface ProductSpecView {
  shape: string;
  shapeSpec: ShapeSpec | undefined;
  finish: string | null;
  gradeFamily: string | null;
  dimensions: string | null;
  sizeRange: string | null;
  tolerance: string | null;
  processing: string | null;
  minOrderQuantity: string | null;
  image: string;
  isLegacy: boolean;
}

const SHAPE_ALIASES: Record<string, ShapeId> = {
  "round bars": "Round Bars",
  "round bar": "Round Bars",
  "square bars": "Square Bars",
  "square bar": "Square Bars",
  "hexagon bars": "Hexagon Bars",
  "hexagon bar": "Hexagon Bars",
  "hexagonal bars": "Hexagon Bars",
  "flat bars": "Flat Bars",
  "flat bar": "Flat Bars",
  "custom profiles": "Custom Profiles",
  "custom profile": "Custom Profiles",
};

/** Derive a display shape from explicit shape first, then category. */
export function shapeOf(p: {
  shape?: string | null;
  category?: string | null;
  name?: string | null;
}): string {
  const raw = (p.shape || p.category || "").trim();
  if (SHAPE_ALIASES[raw.toLowerCase()]) return SHAPE_ALIASES[raw.toLowerCase()];
  if (SHAPE_MAP[raw]) return raw;
  // Legacy records (e.g. pre-existing TMT Rebar stock) are never relabelled as TBI products.
  return "Other / Existing Stock";
}

export function imageForProduct(p: {
  image_key?: string | null;
  shape?: string | null;
  category?: string | null;
}): string {
  if (p.image_key && SHAPE_MAP[p.image_key]) return SHAPE_MAP[p.image_key].image;
  const shape = shapeOf(p);
  return SHAPE_MAP[shape]?.image ?? "/images/tbi/about-us.jpeg";
}

export function productSpec(p: Product): ProductSpecView {
  const shape = shapeOf(p);
  const shapeSpec = SHAPE_MAP[shape];
  const isLegacy = !shapeSpec;
  return {
    shape,
    shapeSpec,
    finish: p.finish ?? null,
    gradeFamily: p.grade_family ?? null,
    dimensions: p.dimensions ?? ([p.diameter, p.length].filter(Boolean).join(" × ") || null),
    sizeRange: p.size_range ?? (
      p.finish === "Black (Hot Rolled)"
        ? shapeSpec?.blackRange ?? null
        : p.finish === "Bright (Cold Drawn)"
          ? shapeSpec?.brightRange ?? null
          : null
    ),
    tolerance: p.tolerance ?? null,
    processing: p.processing ?? null,
    minOrderQuantity: p.min_order_quantity ?? null,
    image: imageForProduct(p),
    isLegacy,
  };
}

export function gradeCategoryOf(grade: string | null | undefined): GradeCategory | undefined {
  if (!grade) return undefined;
  const g = grade.toLowerCase();
  return GRADE_CATEGORIES.find((c) => g.includes(c.id.toLowerCase()));
}
