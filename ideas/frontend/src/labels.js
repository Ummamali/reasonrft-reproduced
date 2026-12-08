import { createContext, useContext } from "react";

// The interface's wording, from GET /api/project (defaults are filled in by the backend).
export const Labels = createContext({});
export const useLabels = () => useContext(Labels);
