import { createContext, useContext, useEffect, useState } from "react";

import { getModelInfo } from "./api";

const ModelContext = createContext({
  model: null,
  loading: true,
  error: null,
});

export function ModelProvider({ children }) {
  const [state, setState] = useState({
    model: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;

    getModelInfo()
      .then((model) => {
        if (!cancelled) {
          setState({ model, loading: false, error: null });
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setState({ model: null, loading: false, error: error.message });
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <ModelContext.Provider value={state}>{children}</ModelContext.Provider>
  );
}

export function useModel() {
  return useContext(ModelContext);
}
