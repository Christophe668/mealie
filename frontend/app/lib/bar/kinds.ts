/** What the bottle form suggests; any other text works too. Every name here is one the server's matching knows. */
const KINDS = {
  en: [
    "gin", "vodka", "white rum", "dark rum", "aged rum", "spiced rum", "cachaça", "tequila", "mezcal", "bourbon",
    "rye whiskey", "scotch", "irish whiskey", "cognac", "calvados", "sweet vermouth", "dry vermouth", "bianco vermouth",
    "campari", "aperol", "triple sec", "orange liqueur", "coffee liqueur", "amaretto", "elderflower liqueur",
    "crème de cassis", "maraschino", "peach liqueur", "absinthe", "pastis", "angostura bitters", "orange bitters",
    "sparkling wine", "prosecco", "champagne", "port",
  ],
  fr: [
    "gin", "vodka", "rhum blanc", "rhum ambré", "rhum vieux", "rhum épicé", "cachaça", "tequila", "mezcal", "bourbon",
    "whisky", "scotch", "whisky de seigle", "cognac", "armagnac", "calvados", "vermouth rouge", "vermouth sec",
    "vermouth blanc", "campari", "aperol", "triple sec", "liqueur d'orange", "liqueur de café", "amaretto",
    "liqueur de sureau", "crème de cassis", "marasquin", "liqueur de pêche", "absinthe", "pastis", "angostura",
    "crémant", "prosecco", "champagne", "porto",
  ],
};

/** The suggested kinds in the interface's language, plus the ones already used in this bar. */
export function kindSuggestions(locale: string, used: string[]): string[] {
  const suggested = locale.startsWith("fr") ? KINDS.fr : KINDS.en;
  const known = new Set(suggested.map(kind => kind.toLocaleLowerCase()));
  const own = new Set(used.map(kind => kind.trim()).filter(kind => kind && !known.has(kind.toLocaleLowerCase())));
  return [...own, ...suggested];
}
