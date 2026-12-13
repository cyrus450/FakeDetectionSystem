import api from "@/lib/api";
import { API_ENDPOINTS } from "@/lib/constants";
import { DashboardData } from "@/types/dashboard";

class DashboardService {

  async getStatistics(): Promise<DashboardData> {

    const response = await api.get<DashboardData>(API_ENDPOINTS.DASHBOARD);

    return response.data;

  }

}

const dashboardService = new DashboardService();
export default dashboardService;
