import { _decorator, Component, Node, Vec3, Camera } from 'cc';
const { ccclass, property } = _decorator;

@ccclass('UIFollowCameraX')
export class UIFollowCameraX extends Component {

    @property(Camera)
    camera: Camera | null = null;

    private initialDiffX: number = 0;

    start() {
        if (!this.camera) {
            this.camera = this.node.scene.getComponentInChildren(Camera);
        }
        if (this.camera) {
            this.initialDiffX = this.node.position.x - this.camera.node.position.x;
        }
    }

    lateUpdate() {   // lateUpdate лучше, чтобы отработало после движения камеры
        if (!this.camera) return;

        const camX = this.camera.node.position.x;
        const targetX = camX + this.initialDiffX;

        this.node.setPosition(
            new Vec3(
                targetX,
                this.node.position.y,
                this.node.position.z
            )
        );
    }
}