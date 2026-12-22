export interface H3ResolutionState {
  projectId: number | null;
  referenceLayerId: string | undefined;
  resolution: number | null;
}

export const H3_RESOLUTION_CHANGED = "H3_RESOLUTION_CHANGED";

export default function h3ResolutionReducer(
  state: H3ResolutionState | null = null,
  action: { type: string; payload?: H3ResolutionState },
): H3ResolutionState | null {
  return action.type === H3_RESOLUTION_CHANGED ? action.payload ?? null : state;
}
