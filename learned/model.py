"""Object crops with free labels, the classifier, and its training."""
import json
import time

import numpy as np

from colour.report import pair_objects
from locate.queries import apply_steps, listed_objects, steps
from mark.draw import boxes_found, pixels, start_labels

from .settings import ATTRIBUTES, BATCH, CROP, EPOCHS, LR, PAD, RESULTS

MOVE = "change_position"


def crop(image, box):
    """CROP x CROP crop (float, 0-1, HWC) of a box (0-1000 units) enlarged by PAD, and the box features."""
    from PIL import Image
    h, w, _ = image.shape
    bw, bh = box[2] - box[0], box[3] - box[1]
    x1, x2 = max(0, box[0] - PAD * bw), min(1000, box[2] + PAD * bw)
    y1, y2 = max(0, box[1] - PAD * bh), min(1000, box[3] + PAD * bh)
    a, b = int(x1 * w / 1000), max(int(x2 * w / 1000), int(x1 * w / 1000) + 1)
    c, d = int(y1 * h / 1000), max(int(y2 * h / 1000), int(y1 * h / 1000) + 1)
    patch = Image.fromarray((image[c:d, a:b] * 255).astype(np.uint8)).resize((CROP, CROP), Image.BILINEAR)
    return np.asarray(patch, np.float32) / 255, np.array([bh / 1000, bw / 1000, box[3] / 1000], np.float32)


def training_crops(questions, records, threshold, image_path):
    """Crops with labels from the training questions. Returns (crops, features, labels {attribute: ids}, valid)."""
    xs, fs, ys, valid = [], [], {a: [] for a in ATTRIBUTES}, []
    counts = {"objects listed": 0, "start crops": 0, "final crops": 0}
    for q in questions:
        objects = listed_objects(q["problem"])
        counts["objects listed"] += len(objects)
        colours = [o["color"] for o in objects.values()]
        unique = {k: o for k, o in objects.items() if colours.count(o["color"]) == 1}
        hs, hf = q["images"]
        if hs not in records or hf not in records:
            continue
        si, fi = pixels(image_path(hs)), pixels(image_path(hf))
        start = start_labels(unique, {}, boxes_found(records[hs], threshold), si)
        after = apply_steps(objects, [s for s in steps(q["answer"]) if s[0] != MOVE])
        pairs = pair_objects(start, fi, boxes_found(records[hf], threshold), None,
                             {k: after[k]["color"] for k in start})
        for image, boxes, attrs, key in [(si, start, objects, "start crops"),
                                         (fi, {k: v[0] for k, v in pairs.items()}, after, "final crops")]:
            for k, box in boxes.items():
                x, f = crop(image, box)
                xs.append(x); fs.append(f); valid.append(q["valid"])
                for a, values in ATTRIBUTES.items():
                    ys[a].append(values.index(attrs[k][a]) if attrs[k][a] in values else -100)
                counts[key] += 1
    print("Training crops:", counts, flush=True)
    return np.stack(xs), np.stack(fs), {a: np.array(v) for a, v in ys.items()}, np.array(valid)


def build_model():
    import torch
    import torchvision

    class Checker(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.backbone = torchvision.models.resnet18(weights=torchvision.models.ResNet18_Weights.DEFAULT)
            self.backbone.fc = torch.nn.Identity()
            self.heads = torch.nn.ModuleDict({a: torch.nn.Linear(512 + 3, len(v)) for a, v in ATTRIBUTES.items()})
            self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
            self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

        def forward(self, x, f):
            z = self.backbone((x - self.mean) / self.std)
            z = torch.cat([z, f * 3], dim=1)
            return {a: head(z) for a, head in self.heads.items()}

    return Checker()


def to_tensors(xs, fs):
    import torch
    return torch.from_numpy(xs).permute(0, 3, 1, 2).contiguous(), torch.from_numpy(fs)


def train(xs, fs, ys, valid, folder=None):
    """Train and save checker.pt and checker_accuracy.json in folder (default RESULTS)."""
    folder = folder or RESULTS
    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(0)
    model = build_model().to(device)
    x, f = to_tensors(xs, fs)
    y = {a: torch.from_numpy(v).long() for a, v in ys.items()}
    tr, va = np.where(~valid)[0], np.where(valid)[0]
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EPOCHS * (len(tr) // BATCH + 1))
    loss_fn = torch.nn.CrossEntropyLoss(ignore_index=-100)
    start = time.time()
    for epoch in range(EPOCHS):
        model.train()
        order = np.random.default_rng(epoch).permutation(tr)
        total = 0.0
        for i in range(0, len(order), BATCH):
            idx = torch.from_numpy(order[i:i + BATCH])
            xb = x[idx].to(device)
            if np.random.default_rng(epoch * 1000 + i).random() < 0.5:  # left-right flip keeps every attribute
                xb = xb.flip(3)
            out = model(xb, f[idx].to(device))
            loss = sum(loss_fn(out[a], y[a][idx].to(device)) for a in ATTRIBUTES)
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
            total += loss.item() * len(idx)
        acc = accuracy(model, x[va], f[va], {a: v[va] for a, v in y.items()}, device)
        print(f"epoch {epoch + 1}/{EPOCHS}: loss {total / len(tr):.3f}, held-out accuracy "
              + ", ".join(f"{a} {v:.1%}" for a, v in acc.items()) + f" ({time.time() - start:.0f}s)", flush=True)
    folder.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), folder / "checker.pt")
    (folder / "checker_accuracy.json").write_text(json.dumps(
        {"held-out accuracy": {a: round(v, 4) for a, v in acc.items()}, "train crops": int(len(tr)),
         "held-out crops": int(len(va))}, indent=1), encoding="utf-8")
    return model


def accuracy(model, x, f, y, device):
    import torch
    model.eval()
    probs = predict(model, x, f, device)
    out = {}
    for a in ATTRIBUTES:
        ok = y[a].numpy() >= 0
        out[a] = float((probs[a].argmax(1)[ok] == y[a].numpy()[ok]).mean()) if ok.any() else float("nan")
    return out


def predict(model, x, f, device):
    import torch
    model.eval()
    out = {a: [] for a in ATTRIBUTES}
    with torch.no_grad():
        for i in range(0, len(x), 512):
            res = model(x[i:i + 512].to(device), f[i:i + 512].to(device))
            for a in ATTRIBUTES:
                out[a].append(torch.softmax(res[a], 1).cpu().numpy())
    return {a: np.concatenate(v) for a, v in out.items()}


def load_model(folder=None):
    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = build_model()
    model.load_state_dict(torch.load((folder or RESULTS) / "checker.pt", map_location="cpu"))
    return model.to(device).eval(), device
