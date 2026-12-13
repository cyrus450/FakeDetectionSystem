"use client";

import { useState } from "react";

import UploadService, {
  DetectionResponse,
  UploadModality,
} from "@/services/upload.service";
import { getApiErrorMessage } from "@/lib/api";

export function useUpload() {

  const [loading, setLoading] =
    useState(false);

  const [progress, setProgress] =
    useState(0);

  const [error, setError] =
    useState("");

  const [result, setResult] =
    useState<DetectionResponse | null>(null);

  // ---------------------------------------
  // Upload File
  // ---------------------------------------

  const upload = async (
    file: File,
    expectedModality?: UploadModality,
  ): Promise<DetectionResponse | null> => {

    try {

      setLoading(true);

      setProgress(0);

      setError("");

      setResult(null);

      const response =
      await UploadService.upload(
        file,
        expectedModality,
        (value) => {

            setProgress(value);

          }
        );

      setProgress(100);

      setResult(response);

      return response;

    }

    catch (err: unknown) {
      setError(
        err instanceof Error &&
          !(typeof err === "object" && err !== null && "response" in err)
          ? err.message
          : getApiErrorMessage(err)
      );

      return null;

    }

    finally {

      setLoading(false);

    }

  };

  // ---------------------------------------
  // Reset
  // ---------------------------------------

  const reset = () => {

    setProgress(0);

    setResult(null);

    setError("");

  };

  return {

    upload,

    loading,

    progress,

    error,

    result,

    reset,

  };

}
