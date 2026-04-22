import { _decorator, Component, Node, Prefab, UITransform, find, instantiate } from 'cc';

const { ccclass, property } = _decorator;

@ccclass('LevelGenerator')
export class LevelGenerator extends Component {
    @property({
        displayName: 'Chunk Prefix',
        tooltip: 'Только узлы с этим префиксом считаются чанками уровня',
    })
    private chunkNamePrefix = 'LevelChunk_';

    @property({
        displayName: 'Spawn Buffer',
        tooltip: 'На каком расстоянии до правого края камеры должен появляться следующий чанк',
    })
    private spawnAheadDistance = 900;

    @property({
        displayName: 'Despawn Behind',
        tooltip: 'На каком расстоянии слева от камеры чанк можно удалить',
    })
    private despawnBehindDistance = 500;

    @property({
        type: Prefab,
        displayName: 'Chunk Prefab',
        tooltip: 'Необязательный префаб-образец для будущего расширения',
    })
    private chunkPrefab: Prefab | null = null;

    private templateChunk: Node | null = null;
    private cameraNode: Node | null = null;
    private chunkWidth = 0;
    private nextCloneIndex = 1;

    onLoad() {
        this.refreshTemplateChunk();
    }

    update() {
        this.refreshTemplateChunk();
        this.ensureForwardChunks();
        this.cleanupFarLeftChunks();
    }

    private refreshTemplateChunk() {
        if (this.templateChunk && this.templateChunk.isValid) {
            this.chunkWidth = this.getChunkWidth(this.templateChunk);
            return;
        }

        const chunks = this.getChunksSorted();
        if (chunks.length === 0) return;

        this.templateChunk = chunks[0];
        this.chunkWidth = this.getChunkWidth(this.templateChunk);
    }

    private ensureForwardChunks() {
        const chunks = this.getChunksSorted();
        if (chunks.length === 0 || !this.templateChunk || !this.templateChunk.isValid) return;

        const cameraRightEdge = this.getCameraRightEdge();

        let lastChunk = chunks[chunks.length - 1];
        while (this.getRightEdge(lastChunk) <= cameraRightEdge + this.spawnAheadDistance) {
            lastChunk = this.spawnNextChunk(lastChunk);
        }
    }

    private cleanupFarLeftChunks() {
        const chunks = this.getChunksSorted();
        if (chunks.length <= 1) return;

        const cameraLeftEdge = this.getCameraLeftEdge();

        for (const chunk of chunks) {
            if (!chunk || !chunk.isValid) continue;

            if (this.getRightEdge(chunk) < cameraLeftEdge - this.despawnBehindDistance) {
                chunk.destroy();
            }
        }
    }

    private spawnNextChunk(previousChunk: Node) {
        if (!this.templateChunk || !this.templateChunk.isValid) {
            return previousChunk;
        }

        const source = this.chunkPrefab ? instantiate(this.chunkPrefab) : instantiate(this.templateChunk);
        const nextChunk = source;
        nextChunk.name = `${this.templateChunk.name}_${this.nextCloneIndex++}`;
        previousChunk.parent?.addChild(nextChunk);
        nextChunk.setSiblingIndex(previousChunk.getSiblingIndex() + 1);

        const previousPosition = previousChunk.position;
        nextChunk.setPosition(previousPosition.x + this.chunkWidth, previousPosition.y, previousPosition.z);
        return nextChunk;
    }

    private getChunksSorted() {
        const canvas = find('Canvas');
        if (!canvas) return [];

        const chunks: Node[] = [];
        const visit = (node: Node) => {
            if (node.name.startsWith(this.chunkNamePrefix)) {
                chunks.push(node);
                return;
            }

            for (const child of node.children) {
                visit(child);
            }
        };

        visit(canvas);
        chunks.sort((a, b) => a.position.x - b.position.x);
        return chunks;
    }

    private getChunkWidth(chunk: Node) {
        const uiTransform = chunk.getComponent(UITransform);
        return uiTransform?.contentSize.width ?? 0;
    }

    private getCameraNode() {
        if (this.cameraNode && this.cameraNode.isValid) {
            return this.cameraNode;
        }

        this.cameraNode = find('Canvas/Camera');
        return this.cameraNode;
    }

    private getCameraHalfWidth() {
        const canvas = find('Canvas');
        const canvasTransform = canvas?.getComponent(UITransform);
        return (canvasTransform?.contentSize.width ?? 1920) * 0.5;
    }

    private getCameraRightEdge() {
        const camera = this.getCameraNode();
        if (!camera) return this.getCameraHalfWidth();

        return camera.position.x + this.getCameraHalfWidth();
    }

    private getCameraLeftEdge() {
        const camera = this.getCameraNode();
        if (!camera) return -this.getCameraHalfWidth();

        return camera.position.x - this.getCameraHalfWidth();
    }

    private getRightEdge(chunk: Node) {
        return chunk.position.x + this.chunkWidth * 0.5;
    }
}
