import {
    _decorator,
    CCFloat,
    CCInteger,
    Component,
    Label,
    Node,
    Prefab,
    Sprite,
    SpriteFrame,
    Tween,
    UITransform,
    Vec3,
    instantiate,
    tween,
    find,
} from 'cc';
import { Coin } from './Coin';
import { planMoneyBreakdown, pickNearestMoneyDenomination, type MoneyBreakdownPiece } from './MoneyBreakdown';
import { activateSpawnedMoneyNode, applySpritePreservingSize, captureNodeWorldScale, prepareMoneyPrefabForSpawn, restoreNodeWorldScale } from './MoneySpawnUtils';

const { ccclass, property } = _decorator;

const SPAWN_GROUP = { name: 'Появление монет', id: 'moneySpawn', displayOrder: 0 };
const FLIGHT_GROUP = { name: 'Полёт', id: 'moneyFlight', displayOrder: 1 };

export type MoneyFlyPiece = MoneyBreakdownPiece;

type MoneyFlightParams = {
    peakPos: Vec3;
    endOfFallPos: Vec3;
    phaseUpDuration: number;
    phaseDownDuration: number;
    collectSpeedVaried: number;
    targetScale: Vec3;
    totalRotation: number;
    rotationDuration: number;
};

@ccclass('MoneyDenominationTier')
export class MoneyDenominationTier {
    @property({
        type: CCInteger,
        displayName: 'Denomination',
        tooltip: 'Номинал одной монеты (₽). Для продажи сумма разбивается жадно по убыванию номиналов.',
    })
    denomination = 10;

    @property({
        type: SpriteFrame,
        displayName: 'Sprite',
        tooltip: 'Спрайт для этого номинала. Если пусто — берётся из Money prefab.',
    })
    sprite: SpriteFrame | null = null;
}

@ccclass('MoneyFlyToScoreboard')
export class MoneyFlyToScoreboard extends Component {
    public static instance: MoneyFlyToScoreboard | null = null;

    @property({ type: Label, displayName: 'Score Label' })
    scoreLabel: Label | null = null;

    @property({
        type: Prefab,
        displayName: 'Money Visual Prefab',
        tooltip: 'Префаб Money для визуала выплат от скупщика (Custom Money Amount + спрайт по номиналу).',
    })
    moneyVisualPrefab: Prefab | null = null;

    @property({
        type: CCFloat,
        displayName: 'End Scale',
        tooltip: 'До какого scale уменьшается монета к моменту прилёта (1 = без уменьшения)',
    })
    endScale = 0.1;

    @property({
        type: [MoneyDenominationTier],
        displayName: 'Denominations',
        tooltip: 'Номиналы для разбивки суммы (полёт к табло и бонусный дроп). Пример: 290₽ → 2×100 + 9×10.',
    })
    denominations: MoneyDenominationTier[] = [];

    @property({
        type: CCFloat,
        group: SPAWN_GROUP,
        displayName: 'Spawn Spread Duration',
        tooltip: 'За сколько секунд (макс.) по очереди стартуют все монеты. Пример: 0.2 = 11 монет разойдутся за ~0.2с, а не за 1+ сек. Поставь 0 — все сразу.',
    })
    spawnSpreadDuration = 0.2;

    @property({
        type: CCFloat,
        group: SPAWN_GROUP,
        displayName: 'Spawn Spread Jitter',
        tooltip: 'Случайная добавка к задержке старта каждой монеты (сек).',
    })
    spawnSpreadJitter = 0.02;

    @property({
        type: CCFloat,
        group: SPAWN_GROUP,
        displayName: 'Stagger Delay (legacy)',
        tooltip: 'Используется только если Spawn Spread Duration = 0. Пауза между стартами монет.',
    })
    staggerDelay = 0.03;

    @property({
        type: CCFloat,
        group: SPAWN_GROUP,
        displayName: 'Stagger Random (legacy)',
        tooltip: 'Используется только если Spawn Spread Duration = 0.',
    })
    staggerRandom = 0.02;

    @property({
        type: CCFloat,
        group: SPAWN_GROUP,
        displayName: 'Speed Multiplier',
        tooltip: 'При большом количестве монет сжимает окно появления (0 = без сжатия).',
    })
    speedMultiplier = 0.005;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Base Radius', tooltip: 'Базовый радиус разлёта монет' })
    baseRadius = 100;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Radius Variation', tooltip: 'Случайное отклонение радиуса разлёта' })
    radiusVariation = 200;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Min Radius', tooltip: 'Минимальный радиус разлёта' })
    minRadius = 50;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Scatter Speed', tooltip: 'Длительность фазы взлёта/падения (сек)' })
    scatterSpeed = 0.3;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Speed Variation', tooltip: 'Случайная вариация скорости фаз' })
    speedVariation = 0.6;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Collect Speed', tooltip: 'Длительность полёта к табло после разлёта (сек)' })
    collectSpeed = 0.3;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Peak Height', tooltip: 'Высота пика траектории' })
    peakHeight = 200;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Peak Height Variation', tooltip: 'Случайная вариация высоты пика' })
    peakHeightVariation = 100;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Fall Speed', tooltip: 'Скорость падения после пика (пикс/сек)' })
    fallSpeed = 500;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Rotation Speed', tooltip: 'Скорость вращения (град/сек)' })
    rotationSpeed = 360;

    @property({ type: CCFloat, group: FLIGHT_GROUP, displayName: 'Rotation Variation', tooltip: 'Случайная вариация скорости вращения' })
    rotationVariation = 180;

    onLoad() {
        MoneyFlyToScoreboard.instance = this;
        this.resolveScoreLabel();
    }

    onDestroy() {
        if (MoneyFlyToScoreboard.instance === this) {
            MoneyFlyToScoreboard.instance = null;
        }
    }

    /** Выплата от скупщика: монеты на уровне чанка (рядом со скупщиком), скроллятся с миром до старта полёта. */
    public async flySalePayout(
        sourceNode: Node,
        totalAmount: number,
        onArrive?: () => void,
        onPieceArrive?: (amount: number) => void,
    ) {
        if (!sourceNode?.isValid) {
            onArrive?.();
            return;
        }

        const pieces = this.planBreakdown(totalAmount);
        const flights: Array<{ node: Node; amount: number }> = [];

        for (const piece of pieces) {
            const visual = this.createSaleMoneyVisual(piece.amount, piece.sprite);
            if (!visual) {
                continue;
            }

            this.attachToScrollSource(visual, sourceNode);
            flights.push({ node: visual, amount: piece.amount });
        }

        if (flights.length === 0) {
            onPieceArrive?.(totalAmount);
            onArrive?.();
            return;
        }

        await this.flyVisualFlights(flights, sourceNode, onPieceArrive);
        onArrive?.();
    }

    /** Подбор на уровне: летит как есть, без смены спрайта и номиналов. */
    public async flyGameplayVisual(
        visualNode: Node,
        onArrive?: () => void,
    ) {
        if (!visualNode?.isValid) {
            onArrive?.();
            return;
        }

        await this.flyVisuals([visualNode], null);
        onArrive?.();
    }

    /** Оплата продавцу: монеты вылетают из табло к персонажу продавца. */
    public async flyPurchasePayment(targetNode: Node, totalAmount: number) {
        this.resolveScoreLabel();

        const labelNode = this.scoreLabel?.node;
        if (!labelNode?.isValid || !targetNode?.isValid || totalAmount <= 0) {
            return;
        }

        const targetWorldPos = targetNode.getWorldPosition(new Vec3());
        const targetLocalPos = new Vec3();
        this.node.inverseTransformPoint(targetLocalPos, targetWorldPos);

        const startWorldPos = labelNode.getWorldPosition(new Vec3());
        const pieces = this.planBreakdown(totalAmount);
        const visuals: Node[] = [];

        for (const piece of pieces) {
            const visual = this.createSaleMoneyVisual(piece.amount, piece.sprite);
            if (!visual) {
                continue;
            }

            this.attachToFlyLayer(visual, startWorldPos);
            visuals.push(visual);
        }

        if (visuals.length === 0) {
            return;
        }

        await this.flyVisualsToTarget(visuals, targetLocalPos);
    }

    public planBreakdown(totalAmount: number): MoneyFlyPiece[] {
        return planMoneyBreakdown(totalAmount, this.denominations ?? []);
    }

    /** Спрайт ближайшего номинала к сумме (из списка Denominations). */
    public resolveSpriteForAmount(amount: number): SpriteFrame | null {
        const tier = pickNearestMoneyDenomination(amount, this.denominations ?? []);
        return tier?.sprite ?? null;
    }

    public static getInstance(): MoneyFlyToScoreboard | null {
        if (MoneyFlyToScoreboard.instance?.isValid) {
            return MoneyFlyToScoreboard.instance;
        }

        const found = find('Canvas')?.getComponentInChildren(MoneyFlyToScoreboard)
            ?? find('MoneyFlyToScoreboard')?.getComponent(MoneyFlyToScoreboard)
            ?? null;
        MoneyFlyToScoreboard.instance = found;
        return found;
    }

    public static resolveSpriteForAmount(amount: number): SpriteFrame | null {
        return MoneyFlyToScoreboard.getInstance()?.resolveSpriteForAmount(amount) ?? null;
    }

    /** Собираемая монета с номиналом и спрайтом (бонусный дроп скупщика). */
    public createCollectibleMoneyVisual(amount: number, spriteFrame: SpriteFrame | null): Node | null {
        return this.createMoneyVisual(amount, spriteFrame, false);
    }

    private async flyVisuals(visuals: Node[], scrollSource: Node | null) {
        await this.flyVisualFlights(
            visuals.map((node) => ({ node, amount: 0 })),
            scrollSource,
        );
    }

    private async flyVisualFlights(
        flights: ReadonlyArray<{ node: Node; amount: number }>,
        scrollSource: Node | null,
        onPieceArrive?: (amount: number) => void,
    ) {
        this.resolveScoreLabel();
        const labelNode = this.scoreLabel?.node;
        if (!labelNode?.isValid) {
            for (const flight of flights) {
                if (flight.node?.isValid) {
                    flight.node.destroy();
                }
            }
            return;
        }

        if (flights.length === 0) {
            return;
        }

        const targetWorldPos = labelNode.getWorldPosition(new Vec3());
        const targetLocalPos = new Vec3();
        this.node.inverseTransformPoint(targetLocalPos, targetWorldPos);

        const coinCount = flights.length;
        const useScrollSource = scrollSource?.isValid ?? false;

        await Promise.all(flights.map((flight, index) => new Promise<void>((resolve) => {
            const node = flight.node;
            if (!node?.isValid) {
                resolve();
                return;
            }

            if (!useScrollSource) {
                if (node.parent !== this.node) {
                    const worldPos = node.getWorldPosition(new Vec3());
                    this.attachToFlyLayer(node, worldPos);
                }

                const startLocalPos = new Vec3();
                this.node.inverseTransformPoint(startLocalPos, node.getWorldPosition(new Vec3()));
                node.setPosition(startLocalPos);
            }

            this.animateSingleVisual(node, index, coinCount, targetLocalPos, () => {
                if (flight.amount > 0) {
                    onPieceArrive?.(flight.amount);
                }
                resolve();
            }, useScrollSource);
        })));
    }

    private async flyVisualsToTarget(visuals: Node[], targetLocalPos: Vec3) {
        await Promise.all(visuals.map((node, index) => new Promise<void>((resolve) => {
            if (!node?.isValid) {
                resolve();
                return;
            }

            const stagger = this.computeSpawnStagger(index, visuals.length, 1);
            const duration = Math.max(0.2, this.collectSpeed);

            tween(node)
                .delay(stagger)
                .to(duration, { position: targetLocalPos.clone() }, { easing: 'sineIn' })
                .call(() => {
                    if (node.isValid) {
                        node.destroy();
                    }
                    resolve();
                })
                .start();
        })));
    }

    private animateSingleVisual(
        node: Node,
        index: number,
        coinCount: number,
        targetLocalPos: Vec3,
        onComplete: () => void,
        detachFromScrollSource: boolean,
    ) {
        const speedFactor = Math.max(0.2, 1 - (coinCount - 1) * this.speedMultiplier);
        const stagger = this.computeSpawnStagger(index, coinCount, speedFactor);

        Tween.stopAllByTarget(node);

        const startFlight = () => {
            if (!node?.isValid) {
                onComplete();
                return;
            }

            if (detachFromScrollSource) {
                this.detachToFlyLayer(node);
            }

            const startLocalPos = new Vec3();
            this.node.inverseTransformPoint(startLocalPos, node.getWorldPosition(new Vec3()));
            node.setPosition(startLocalPos);

            const params = this.buildFlightParams(node, index, coinCount, startLocalPos);
            this.runFlightTweens(node, params, targetLocalPos, onComplete);
        };

        if (stagger > 0) {
            tween(node)
                .delay(stagger)
                .call(startFlight)
                .start();
            return;
        }

        startFlight();
    }

    private buildFlightParams(
        node: Node,
        index: number,
        coinCount: number,
        startLocalPos: Vec3,
    ): MoneyFlightParams {
        const speedFactor = Math.max(0.2, 1 - (coinCount - 1) * this.speedMultiplier);

        const angle = Math.random() * Math.PI * 2;
        const radius = Math.max(this.minRadius, this.baseRadius + Math.random() * this.radiusVariation);
        const offsetX = Math.cos(angle) * radius;
        const offsetY = Math.sin(angle) * radius;
        const peakHeight = this.peakHeight + Math.random() * this.peakHeightVariation;

        const baseScatterSpeed = this.scatterSpeed + (Math.random() - 0.5) * this.speedVariation;
        const baseCollectSpeed = this.collectSpeed + (Math.random() - 0.5) * this.speedVariation;
        const scatterSpeedVaried = Math.max(0.05, baseScatterSpeed * speedFactor);
        const collectSpeedVaried = Math.max(0.05, baseCollectSpeed * speedFactor);

        const phaseUpDuration = scatterSpeedVaried;
        const phaseDownDuration = scatterSpeedVaried;
        const fallDistance = this.fallSpeed * phaseDownDuration;

        const peakPos = new Vec3(
            startLocalPos.x + offsetX,
            startLocalPos.y + peakHeight,
            startLocalPos.z,
        );
        const endOfFallPos = new Vec3(peakPos.x, peakPos.y - fallDistance, peakPos.z);

        const startScale = node.scale.clone();
        const endScaleFactor = Math.max(0.01, this.endScale);
        const targetScale = new Vec3(
            startScale.x * endScaleFactor,
            startScale.y * endScaleFactor,
            startScale.z * endScaleFactor,
        );

        const rotationDirection = Math.random() > 0.5 ? 1 : -1;
        const rotationSpeedVaried = (
            this.rotationSpeed + (Math.random() - 0.5) * this.rotationVariation
        ) * rotationDirection;
        const rotationDuration = phaseUpDuration + phaseDownDuration + collectSpeedVaried;

        return {
            peakPos,
            endOfFallPos,
            phaseUpDuration,
            phaseDownDuration,
            collectSpeedVaried,
            targetScale,
            totalRotation: rotationSpeedVaried * rotationDuration,
            rotationDuration,
        };
    }

    private runFlightTweens(
        node: Node,
        params: MoneyFlightParams,
        targetLocalPos: Vec3,
        onComplete: () => void,
    ) {
        tween(node)
            .to(params.phaseUpDuration, { position: params.peakPos }, { easing: 'sineOut' })
            .to(params.phaseDownDuration, { position: params.endOfFallPos }, { easing: 'sineIn' })
            .parallel(
                tween().to(params.collectSpeedVaried, { position: targetLocalPos.clone() }, { easing: 'linear' }),
                tween().to(params.collectSpeedVaried, { scale: params.targetScale }, { easing: 'sineIn' }),
            )
            .call(() => {
                if (node.isValid) {
                    node.destroy();
                }
                onComplete();
            })
            .start();

        tween(node)
            .by(params.rotationDuration, { angle: params.totalRotation }, { easing: 'linear' })
            .start();
    }

    private computeSpawnStagger(index: number, coinCount: number, speedFactor: number) {
        if (index <= 0) {
            return 0;
        }

        const spreadDuration = Math.max(0, this.spawnSpreadDuration);
        if (spreadDuration > 0) {
            const ratio = coinCount <= 1 ? 0 : index / (coinCount - 1);
            const jitter = Math.random() * Math.max(0, this.spawnSpreadJitter);
            return ratio * spreadDuration * speedFactor + jitter;
        }

        return index * (this.staggerDelay + Math.random() * this.staggerRandom) * speedFactor;
    }

    private attachToScrollSource(visual: Node, sourceNode: Node) {
        const spawnWorldPos = sourceNode.getWorldPosition(new Vec3());
        const hucksterRoot = sourceNode.parent ?? sourceNode;
        const scrollParent = hucksterRoot.parent ?? hucksterRoot;

        const prefabWorldScale = captureNodeWorldScale(visual);
        visual.setParent(scrollParent, true);
        visual.setWorldPosition(spawnWorldPos);
        restoreNodeWorldScale(visual, prefabWorldScale);

        const insertIndex = Math.min(
            hucksterRoot.getSiblingIndex() + 1,
            Math.max(0, scrollParent.children.length - 1),
        );
        visual.setSiblingIndex(insertIndex);

        visual.walk((child) => {
            child.layer = scrollParent.layer;
        });
        activateSpawnedMoneyNode(visual);
    }

    private attachToFlyLayer(visual: Node, sourceWorldPosition: Vec3) {
        const worldScale = captureNodeWorldScale(visual);
        visual.setParent(this.node, true);
        visual.setWorldPosition(sourceWorldPosition);
        restoreNodeWorldScale(visual, worldScale);
        visual.walk((child) => {
            child.layer = this.node.layer;
        });
        activateSpawnedMoneyNode(visual);
    }

    private detachToFlyLayer(node: Node) {
        if (node.parent === this.node) {
            return;
        }

        const worldScale = captureNodeWorldScale(node);
        node.setParent(this.node, true);
        restoreNodeWorldScale(node, worldScale);
        node.walk((child) => {
            child.layer = this.node.layer;
        });
    }

    private createSaleMoneyVisual(amount: number, spriteFrame: SpriteFrame | null): Node | null {
        return this.createMoneyVisual(amount, spriteFrame, true);
    }

    private createMoneyVisual(
        amount: number,
        spriteFrame: SpriteFrame | null,
        removePhysics: boolean,
    ): Node | null {
        if (!this.moneyVisualPrefab) {
            return null;
        }

        const visual = instantiate(this.moneyVisualPrefab);
        prepareMoneyPrefabForSpawn(visual, { removePhysics });

        const coin = visual.getComponent(Coin) ?? visual.getComponentInChildren(Coin);
        if (coin) {
            coin.configureMoneyVisual(amount, spriteFrame);
        } else if (spriteFrame) {
            const sprite = visual.getComponent(Sprite) ?? visual.getComponentInChildren(Sprite);
            if (sprite) {
                applySpritePreservingSize(sprite, spriteFrame);
            }
        }

        const transform = visual.getComponent(UITransform) ?? visual.getComponentInChildren(UITransform);
        if (!transform) {
            visual.addComponent(UITransform);
        }

        return visual;
    }

    private resolveScoreLabel() {
        if (this.scoreLabel?.isValid) return;
        this.scoreLabel = this.getComponent(Label) ?? null;
    }
}
