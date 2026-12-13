import api from "@/lib/api";

import { API_ENDPOINTS } from "@/lib/constants";

import { ModelsResponse } from "@/types/model";

class ModelsService {

  async getModels(): Promise<ModelsResponse> {

    const response = await api.get<ModelsResponse>(API_ENDPOINTS.MODELS);

    return response.data;

  }

}

const modelsService = new ModelsService();
export default modelsService;
