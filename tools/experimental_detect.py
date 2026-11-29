"""Offline OpenCLIP classification of explicitly supplied screenshots."""
import argparse

DRIVE = ["a video game screenshot of a character riding a motorcycle",
         "a video game screenshot of a character riding a motorcycle on a road, seen from behind",
         "a video game screenshot of a car on a road, third person view from behind the car",
         "a video game screenshot from inside a car, first person driver's view of the dashboard",
         "a video game screenshot of a character riding a bicycle or a quad bike",
         "a video game screenshot of a boat being driven on water, seen from behind",
         "a video game screenshot of a truck or van driving, seen from behind"]
FOOT = ["a video game screenshot of a character walking on foot, seen from behind",
        "a video game screenshot of a character standing, seen from behind",
        "a video game screenshot of a character aiming a gun, over the shoulder view",
        "a video game screenshot of a person running on foot",
        "a video game screenshot of a character standing next to a parked car or motorcycle",
        "a video game screenshot of a character swimming",
        "a video game screenshot of the inside of a building with a character standing"]
OTHER = ["a video game cutscene with a close-up of people talking",
         "a video game pause menu or map screen",
         "a black loading screen",
         "a wide cinematic landscape shot with no character"]

class Eyes:
    def __init__(self):
        import torch, open_clip
        torch.set_num_threads(2)            # leave the PC to the stream
        self.torch = torch
        self.model, _, self.pre = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
        self.model.eval()
        with torch.no_grad():
            t = self.model.encode_text(open_clip.get_tokenizer("ViT-B-32")(DRIVE + FOOT + OTHER))
            self.text = t / t.norm(dim=-1, keepdim=True)

    def look(self, im):
        """-> (drive, foot, other) shares that add to 1."""
        w, h = im.size
        im = im.crop((int(w * 0.18), int(h * 0.12), int(w * 0.82), int(h * 0.97)))  # the player, not the HUD
        with self.torch.no_grad():
            i = self.model.encode_image(self.pre(im).unsqueeze(0))
            p = (100 * (i / i.norm(dim=-1, keepdim=True)) @ self.text.T).softmax(-1)[0]
        d = p[:len(DRIVE)].sum().item(); f = p[len(DRIVE):len(DRIVE) + len(FOOT)].sum().item()
        return d, f, 1 - d - f



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs="+")
    args = parser.parse_args()
    from PIL import Image
    eyes = Eyes()
    for path in args.images:
        with Image.open(path) as image:
            drive, foot, other = eyes.look(image.convert("RGB"))
        print(f"{path}: drive={drive:.3f} foot={foot:.3f} other={other:.3f}")


if __name__ == "__main__":
    main()
