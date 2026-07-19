import { _decorator, Color, Component, Material, Node, Size, Sorting2D, Sprite, UITransform, Vec2, Vec3 } from 'cc';

const { ccclass, property, requireComponent } = _decorator;

type OutlineOffset = {
    x: number;
    y: number;
};

const OUTLINE_OFFSETS: OutlineOffset[] = [
    { x: 1, y: 0 },
    { x: -1, y: 0 },
    { x: 0, y: 1 },
    { x: 0, y: -1 },
    { x: 1, y: 1 },
    { x: 1, y: -1 },
    { x: -1, y: 1 },
    { x: -1, y: -1 },
];

const DIAGONAL_FACTOR = Math.SQRT1_2;

@ccclass('IconOutlineCopies')
@requireComponent(Sprite)
@requireComponent(UITransform)
export class IconOutlineCopies extends Component {
    @property
    enabledOutline = true;

    @property
    outlineWidth = 4;

    @property(Color)
    outlineColor = new Color(0, 0, 0, 255);

    @property(Material)
    outlineMaterial: Material | null = null;

    private sourceSprite: Sprite | null = null;
    private sourceTransform: UITransform | null = null;
    private outlineRoot: Node | null = null;
    private outlineSprites: Sprite[] = [];
    private runtimeOutlineMaterial: Material | null = null;
    private runtimeOutlineSource: Material | null = null;

    onLoad() {
        this.resolveSource();
        this.syncOutline(true);
    }

    onEnable() {
        this.syncOutline(true);
    }

    onDisable() {
        this.setOutlineVisible(false);
    }

    onValidate() {
        this.syncOutline(true);
    }

    lateUpdate() {
        this.syncOutline(false);
    }

    onDestroy() {
        this.disposeOutlineRoot();
    }

    public refreshOutline() {
        this.syncOutline(true);
    }

    /** Явно убрать обводку-сиблинга (на случай, если ноду сняли с иерархии без onDestroy). */
    public disposeOutlineRoot() {
        if (this.outlineRoot && this.outlineRoot.isValid) {
            this.outlineRoot.destroy();
        }

        this.outlineRoot = null;
        this.outlineSprites.length = 0;
        this.runtimeOutlineMaterial?.destroy();
        this.runtimeOutlineMaterial = null;
        this.runtimeOutlineSource = null;
    }

    private resolveSource() {
        if (!this.sourceSprite || !this.sourceSprite.isValid) {
            this.sourceSprite = this.getComponent(Sprite);
        }

        if (!this.sourceTransform || !this.sourceTransform.isValid) {
            this.sourceTransform = this.getComponent(UITransform);
        }
    }

    private syncOutline(force: boolean) {
        this.resolveSource();

        if (!this.sourceSprite || !this.sourceTransform) {
            return;
        }

        const spriteFrame = this.sourceSprite.spriteFrame;
        const contentSize = this.sourceTransform.contentSize;
        const anchorPoint = this.sourceTransform.anchorPoint;
        const parent = this.node.parent;

        if (!this.node.active || !this.enabledOutline || this.outlineWidth <= 0 || !spriteFrame || !parent) {
            this.setOutlineVisible(false);
            return;
        }

        const outlineRoot = this.ensureOutlineRoot(parent);
        const outlineSprites = this.ensureOutlineSprites();
        if (!outlineRoot || outlineSprites.length === 0) {
            return;
        }

        outlineRoot.active = true;
        outlineRoot.layer = this.node.layer;
        this.syncSorting(outlineRoot);
        outlineRoot.setSiblingIndex(Math.max(0, this.node.getSiblingIndex() - 1));
        outlineRoot.setPosition(this.node.position.x, this.node.position.y, this.node.position.z);
        outlineRoot.setRotationFromEuler(this.node.eulerAngles.x, this.node.eulerAngles.y, this.node.eulerAngles.z);
        outlineRoot.setScale(this.node.scale.x, this.node.scale.y, this.node.scale.z);

        const sourceType = this.sourceSprite.type;
        const sourceTrim = this.sourceSprite.trim;
        const outlineRadiusX = this.getScaleCompensatedOutlineWidth('x');
        const outlineRadiusY = this.getScaleCompensatedOutlineWidth('y');
        const diagonalRadiusX = outlineRadiusX * DIAGONAL_FACTOR;
        const diagonalRadiusY = outlineRadiusY * DIAGONAL_FACTOR;
        const material = this.ensureRuntimeOutlineMaterial();
        if (!material) {
            this.setOutlineVisible(false);
            return;
        }
        material.setProperty('outlineColor', this.outlineColor);

        for (let i = 0; i < outlineSprites.length; i++) {
            const sprite = outlineSprites[i];
            const offset = OUTLINE_OFFSETS[i];
            const transform = sprite.getComponent(UITransform);

            sprite.node.active = true;
            sprite.node.layer = this.node.layer;
            this.applyOutlineSpriteSettings(sprite, transform, {
                spriteFrame,
                sourceType,
                sourceTrim,
                anchorPoint,
                contentSize,
            });
            sprite.color = new Color(255, 255, 255, 255);
            sprite.customMaterial = material;

            const stepX = offset.x !== 0 ? (offset.y !== 0 ? diagonalRadiusX : outlineRadiusX) * offset.x : 0;
            const stepY = offset.y !== 0 ? (offset.x !== 0 ? diagonalRadiusY : outlineRadiusY) * offset.y : 0;
            sprite.node.setPosition(new Vec3(stepX, stepY, 0));
        }
    }

    private applyOutlineSpriteSettings(
        sprite: Sprite,
        transform: UITransform | null,
        settings: {
            spriteFrame: NonNullable<Sprite['spriteFrame']>;
            sourceType: Sprite.Type;
            sourceTrim: boolean;
            anchorPoint: Vec2;
            contentSize: Size;
        },
    ) {
        // Копии всегда в CUSTOM: повторяем итоговый размер и trim исходника,
        // иначе RAW/TRIMMED пересчитывают размер по-своему и расходятся с оригиналом.
        sprite.trim = settings.sourceTrim;
        sprite.type = settings.sourceType;
        sprite.sizeMode = Sprite.SizeMode.CUSTOM;
        sprite.spriteFrame = settings.spriteFrame;

        if (!transform) {
            sprite.markForUpdateRenderData();
            return;
        }

        transform.anchorPoint = new Vec2(settings.anchorPoint.x, settings.anchorPoint.y);
        transform.setContentSize(settings.contentSize);
        sprite.markForUpdateRenderData();
    }

    private getScaleCompensatedOutlineWidth(axis: 'x' | 'y') {
        const scale = Math.abs(axis === 'x' ? this.node.scale.x : this.node.scale.y);
        if (scale <= 0.0001) {
            return this.outlineWidth;
        }

        return this.outlineWidth / scale;
    }

    private ensureRuntimeOutlineMaterial(): Material | null {
        if (!this.outlineMaterial) {
            return null;
        }

        if (this.runtimeOutlineMaterial && this.runtimeOutlineSource === this.outlineMaterial) {
            return this.runtimeOutlineMaterial;
        }

        this.runtimeOutlineMaterial?.destroy();
        this.runtimeOutlineMaterial = new Material();
        this.runtimeOutlineSource = this.outlineMaterial;

        const runtimeMaterial = this.runtimeOutlineMaterial as any;
        if (typeof runtimeMaterial.copy === 'function') {
            runtimeMaterial.copy(this.outlineMaterial);
        } else {
            this.runtimeOutlineMaterial.initialize({ effectName: 'outline-solid' });
        }

        return this.runtimeOutlineMaterial;
    }

    private setOutlineVisible(visible: boolean) {
        if (this.outlineRoot && this.outlineRoot.isValid) {
            this.outlineRoot.active = visible;
        }
    }

    private ensureOutlineRoot(parent: Node): Node | null {
        if (!this.outlineRoot || !this.outlineRoot.isValid) {
            this.outlineRoot = new Node(`IconOutlineCopies_${this.node.uuid}`);
            this.outlineRoot.setParent(parent);
        } else if (this.outlineRoot.parent !== parent) {
            this.outlineRoot.setParent(parent);
        }

        if (this.outlineRoot && !this.outlineRoot.getComponent(UITransform)) {
            this.outlineRoot.addComponent(UITransform);
        }

        return this.outlineRoot;
    }

    private syncSorting(outlineRoot: Node) {
        const sourceSorting = this.getComponent(Sorting2D);
        if (!sourceSorting) return;

        const outlineSorting = outlineRoot.getComponent(Sorting2D) ?? outlineRoot.addComponent(Sorting2D);
        const sourceSortingAny = sourceSorting as any;
        const outlineSortingAny = outlineSorting as any;
        outlineSortingAny.sortingLayer = sourceSortingAny.sortingLayer ?? sourceSortingAny._sortingLayer;
        outlineSortingAny.sortingOrder = sourceSortingAny.sortingOrder ?? sourceSortingAny._sortingOrder;
    }

    private ensureOutlineSprites(): Sprite[] {
        const root = this.outlineRoot;
        if (!root) {
            return [];
        }

        if (this.outlineSprites.length === OUTLINE_OFFSETS.length && this.outlineSprites.every((sprite) => sprite && sprite.isValid)) {
            return this.outlineSprites;
        }

        this.outlineSprites.length = 0;

        for (let i = 0; i < OUTLINE_OFFSETS.length; i++) {
            const childName = `Outline_${i}`;
            let child = root.getChildByName(childName);
            if (!child) {
                child = new Node(childName);
                child.setParent(root);
            }

            if (!child.getComponent(UITransform)) {
                child.addComponent(UITransform);
            }

            let sprite = child.getComponent(Sprite);
            if (!sprite) {
                sprite = child.addComponent(Sprite);
            }

            this.outlineSprites.push(sprite);
        }

        return this.outlineSprites;
    }
}
