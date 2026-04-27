import { _decorator, Component, dynamicAtlasManager, macro } from 'cc';

macro.CLEANUP_IMAGE_CACHE = true;

const { ccclass } = _decorator;

@ccclass('DisableAtlas')
export class DisableAtlas extends Component {
    onLoad() {
        dynamicAtlasManager.enabled = false;
    }
}
