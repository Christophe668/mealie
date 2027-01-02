import { BaseAPI } from "../base/base-clients";
import type {
  BarBottleCreate,
  BarBottleOut,
  BarBottleUpdate,
  BarCocktailCreate,
  BarCocktailOut,
  BarCocktailUpdate,
} from "~/lib/api/types/household";

const prefix = "/api/households/bar";

const routes = {
  bottles: `${prefix}/bottles`,
  bottle: (id: string) => `${prefix}/bottles/${id}`,
  bottleImage: (id: string) => `${prefix}/bottles/${id}/image`,
  cocktails: `${prefix}/cocktails`,
  cocktail: (id: string) => `${prefix}/cocktails/${id}`,
  cocktailImage: (id: string) => `${prefix}/cocktails/${id}/image`,
  importCocktail: `${prefix}/cocktails/import`,
};

function photoForm(file: File) {
  const formData = new FormData();
  formData.append("image", file);
  formData.append("extension", file.name.split(".").pop() ?? "");
  return formData;
}

export class HouseholdBarApi extends BaseAPI {
  getBottles() {
    return this.requests.get<BarBottleOut[]>(routes.bottles);
  }

  createBottle(data: BarBottleCreate) {
    return this.requests.post<BarBottleOut>(routes.bottles, data);
  }

  updateBottle(id: string, data: BarBottleUpdate) {
    return this.requests.put<BarBottleOut, BarBottleUpdate>(routes.bottle(id), data);
  }

  deleteBottle(id: string) {
    return this.requests.delete<BarBottleOut>(routes.bottle(id));
  }

  uploadBottleImage(id: string, file: File) {
    return this.requests.put<BarBottleOut, FormData>(routes.bottleImage(id), photoForm(file));
  }

  deleteBottleImage(id: string) {
    return this.requests.delete<BarBottleOut>(routes.bottleImage(id));
  }

  getCocktails() {
    return this.requests.get<BarCocktailOut[]>(routes.cocktails);
  }

  getCocktail(id: string) {
    return this.requests.get<BarCocktailOut>(routes.cocktail(id));
  }

  createCocktail(data: BarCocktailCreate) {
    return this.requests.post<BarCocktailOut>(routes.cocktails, data);
  }

  updateCocktail(id: string, data: BarCocktailUpdate) {
    return this.requests.put<BarCocktailOut, BarCocktailUpdate>(routes.cocktail(id), data);
  }

  deleteCocktail(id: string) {
    return this.requests.delete<BarCocktailOut>(routes.cocktail(id));
  }

  /** 201 when the page was imported, 200 with the cocktail already there when it had been before. The caller
   * shows a failure itself, next to the link. */
  importCocktail(url: string) {
    return this.requests.post<BarCocktailOut>(routes.importCocktail, { url }, { suppressErrorAlert: true });
  }

  uploadCocktailImage(id: string, file: File) {
    return this.requests.put<BarCocktailOut, FormData>(routes.cocktailImage(id), photoForm(file));
  }

  deleteCocktailImage(id: string) {
    return this.requests.delete<BarCocktailOut>(routes.cocktailImage(id));
  }
}
