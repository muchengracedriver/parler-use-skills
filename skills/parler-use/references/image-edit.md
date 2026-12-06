# 图改图与照片修复

使用 ParlerTech 的 `/v1/images/edits` 接口。通过本工具已有的 `configure` 配置本人 Key，或使用 `PARLER_API_KEY`。调用前从 `models` 返回值选择确切模型 ID。模型目录只代表账户可见模型，图改图能力和权限以实际调用为准。

```bash
python3 <skill-dir>/scripts/parler.py models
python3 <skill-dir>/scripts/parler.py image-edit --model "<MODEL_ID>" --image portrait.jpg --prompt "Correct the color cast and gently lift shadows. Preserve facial features and composition." --out restored.png
```

npm CLI 同样支持 `image-edit`。

```bash
npx parler-use-skills image-edit --model "<MODEL_ID>" --image portrait.jpg --image background.jpg --prompt "Replace only the background of image 1 with the indoor scene in image 2." --size 1024x1536 --quality high --out edited.png
```

- 重复 `--image` 添加参考图，第 1 张作为主要编辑对象。接受 PNG、JPEG、WebP。
- 可用 `--mask` 指定与第 1 张图片同尺寸的 RGBA PNG，透明区域为编辑范围。
- `--prompt-file` 可读取 UTF-8 提示词文件。`--quality` 默认 high，`--output-format` 默认为 png，可选择 jpeg 或 webp。实际尺寸以返回图片为准。
- `--dry-run` 检查本地输入和参数，无需 Key，无网络请求。输出默认拒绝覆盖已有文件。
- 编辑可能计费。请求超时或服务出错时先核对结果及用量，避免重复提交。原图、参考图和提示词会提交给服务商。

## 编辑指引

修色提亮时明确偏色、曝光、阴影和需要保留的纹理。老照片原有模糊细节可保留，减少五官重绘。换景时明确原图的人数、位置、服装、姿势、表情，参考图只提供场景，描述相机在室内还是室外及对应建筑元素。

生成式图改图可能改变身份特征，即使使用蒙版也无法保证锁定原照像素。严格保脸任务应在处理时说明限制，返回后对照原照检查脸型、发际线、眼睛、嘴角和动作。如有明显变化，告知用户实际结果，避免相同条件下反复重跑。用户明确要求像素保持时，需要另行逐像素核验，不能以肉眼相似作为像素一致的依据。
