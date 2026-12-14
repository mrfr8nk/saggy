export const BRAND = {
  name: "Fundo AI", tagline: "Learn • Create • Build • Excel", whatsapp: "263776046121", whatsappPretty: "+263 77 604 6121", site: "fundoai.cv",
  creator: "Darrell Mucheri", partner: "Crejinai Makanyisa",
};
export const waLink = (text = "Hi Fundo AI") => `https://wa.me/${BRAND.whatsapp}?text=${encodeURIComponent(text)}`;
