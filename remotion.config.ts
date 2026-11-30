import { Config } from '@remotion/cli/config';

Config.setEntryPoint('src/index.ts');
Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);
// Smaller files for WhatsApp sharing (higher CRF = smaller file).
Config.setCrf(28);
