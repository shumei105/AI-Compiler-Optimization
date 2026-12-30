import { UIAbility, Want, AbilityConstant } from '@kit.AbilityKit';
import { window } from '@kit.ArkUI';

export default class EntryAbility extends UIAbility {
  onCreate(want: Want, launchParam: AbilityConstant.LaunchParam): void {
    AppStorage.setOrCreate<string>('sq95Plan', String(want.parameters?.['sq95_plan'] ?? ''));
    AppStorage.setOrCreate<string>('sq95Token', String(want.parameters?.['sq95_token'] ?? ''));
  }
  onWindowStageCreate(windowStage: window.WindowStage): void {
    windowStage.loadContent('pages/Index');
  }
}
