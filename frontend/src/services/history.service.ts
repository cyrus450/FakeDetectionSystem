import api from "@/lib/api";
import { API_ENDPOINTS } from "@/lib/constants";
import { HistoryItem } from "@/types/history";

class HistoryService {

  async getHistory(): Promise<HistoryItem[]> {

    if (typeof window !== "undefined") {

      const token = localStorage.getItem("access_token");

      if (!token) {
        return [];
      }

    }

    const response = await api.get<HistoryItem[]>(API_ENDPOINTS.HISTORY);

    return response.data;

  }

}

const historyService = new HistoryService();
export default historyService;
