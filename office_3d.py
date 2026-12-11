import json
import streamlit.components.v1 as components


def render_3d_office(
    agents_state: list,
    active_index: int = -1,
    current_client_brief: dict = None,
    height: int = 740,
    is_meeting: bool = False,
    meeting_turns: list = None,
    turn_duration_ms: int = 3400,
):
    """
    Render không gian văn phòng 3D (Three.js) mượt mà KHÔNG reload iframe giữa các lượt thoại:
    - Khi is_meeting=True và có meeting_turns:
      1. Pha 'entering' (3.2s): 27 nhân sự đi bộ 1 lần từ bàn làm việc vào Phòng họp.
      2. Pha 'discussing' (7 lượt x turn_duration_ms): Đứng tại Phòng họp, tự động chuyển từng người nói,
         đổi bong bóng chat 3D trên đầu & cập nhật thẻ HUD liên tục không nháy màn hình.
      3. Pha 'returning' (3.4s): Họp xong, toàn bộ 27 nhân sự đi bộ từ Phòng họp quay về đúng bàn làm việc.
    """
    agents_json = json.dumps(agents_state, ensure_ascii=False)
    brief_json = json.dumps(current_client_brief or {}, ensure_ascii=False)
    turns_json = json.dumps(meeting_turns or [], ensure_ascii=False)
    meeting_flag = "true" if (is_meeting and meeting_turns) else "false"

    html_code = f"""
    <!DOCTYPE html>
    <html lang="vi">
    <head>
        <meta charset="UTF-8">
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }}
            body {{ overflow: hidden; background: #0b1120; user-select: none; }}
            #canvas-container {{ width: 100vw; height: 100vh; display: block; }}

            .hud-brand {{
                position: absolute; top: 14px; left: 14px;
                background: rgba(15, 23, 42, 0.92); backdrop-filter: blur(12px);
                border: 1px solid rgba(56, 189, 248, 0.45);
                padding: 11px 16px; border-radius: 12px; color: #fff;
                box-shadow: 0 8px 24px rgba(0,0,0,0.45);
                z-index: 20;
            }}
            .hud-brand h2 {{ font-size: 14.5px; font-weight: 800; color: #38bdf8; letter-spacing: 0.4px; }}
            .hud-brand p {{ font-size: 11px; color: #cbd5e1; margin-top: 2px; }}
            .brand-footer {{
                display: flex; align-items: center; gap: 8px; margin-top: 8px;
            }}
            .auto-pill {{
                display: inline-flex; align-items: center; gap: 6px;
                padding: 3px 10px; border-radius: 99px;
                background: rgba(16, 185, 129, 0.2); border: 1px solid rgba(16, 185, 129, 0.5);
                color: #34d399; font-size: 10px; font-weight: 700;
            }}
            .auto-pill.meeting {{
                background: rgba(245, 158, 11, 0.22);
                border-color: rgba(245, 158, 11, 0.65);
                color: #fbbf24;
            }}
            .pulse-dot {{
                width: 7px; height: 7px; border-radius: 50%; background: #10b981;
                animation: pulse 1.4s infinite;
            }}
            .auto-pill.meeting .pulse-dot {{ background: #f59e0b; }}
            @keyframes pulse {{
                0% {{ transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }}
                70% {{ transform: scale(1); box-shadow: 0 0 0 6px rgba(16, 185, 129, 0); }}
                100% {{ transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }}
            }}

            .toggle-sidebar-btn {{
                background: rgba(56, 189, 248, 0.2);
                border: 1px solid rgba(56, 189, 248, 0.5);
                color: #7dd3fc;
                padding: 3px 10px;
                border-radius: 99px;
                font-size: 10px;
                font-weight: 700;
                cursor: pointer;
                transition: all 0.2s ease;
            }}
            .toggle-sidebar-btn:hover {{ background: #0284c7; color: #fff; }}

            .hud-sidebar {{
                position: absolute; top: 112px; left: 14px; width: 292px;
                max-height: calc(100vh - 172px); overflow-y: auto;
                background: rgba(15, 23, 42, 0.92); backdrop-filter: blur(14px);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 12px; padding: 12px; color: #f8fafc;
                box-shadow: 0 12px 32px rgba(0,0,0,0.45);
                transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.25s ease;
                z-index: 15;
            }}
            .hud-sidebar.collapsed {{
                transform: translateX(-330px);
                opacity: 0;
                pointer-events: none;
            }}
            .hud-sidebar::-webkit-scrollbar {{ width: 4px; }}
            .hud-sidebar::-webkit-scrollbar-thumb {{ background: #475569; border-radius: 4px; }}
            .stats-row {{
                display: flex; justify-content: space-between; text-align: center;
                padding-bottom: 10px; margin-bottom: 10px; border-bottom: 1px solid rgba(255,255,255,0.12);
            }}
            .stat-box b {{ display: block; font-size: 16px; color: #ffffff; }}
            .stat-box span {{ font-size: 10px; color: #94a3b8; text-transform: uppercase; font-weight: 700; }}

            .room-group-title {{
                font-size: 10px; font-weight: 800; color: #38bdf8;
                text-transform: uppercase; letter-spacing: 0.5px;
                margin: 10px 0 5px 2px;
            }}
            .room-group-title:first-child {{ margin-top: 0; }}

            .dept-item {{
                display: flex; align-items: center; justify-content: space-between;
                padding: 6px 8px; margin-bottom: 4px; border-radius: 8px;
                background: rgba(30, 41, 59, 0.72); border: 1px solid rgba(255,255,255,0.08);
                cursor: pointer; transition: all 0.15s;
            }}
            .dept-item:hover {{ background: rgba(37, 99, 235, 0.28); border-color: #3b82f6; transform: translateX(2px); }}
            .dept-item.active {{ background: rgba(37, 99, 235, 0.42); border-color: #60a5fa; }}
            .dept-item.speaking {{ background: rgba(217, 119, 6, 0.38); border-color: #fbbf24; }}
            .dept-info {{ display: flex; align-items: center; gap: 7px; overflow: hidden; }}
            .dot {{ width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }}
            .dept-name {{ font-size: 11.5px; font-weight: 700; color: #f1f5f9; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
            .dept-role {{ font-size: 9.5px; color: #94a3b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 168px; }}
            .status-pill {{
                font-size: 9px; font-weight: 700; padding: 2px 6px; border-radius: 99px; white-space: nowrap;
            }}

            .inspector-card {{
                position: absolute; top: 14px; left: 50%; transform: translateX(-50%);
                background: rgba(15, 23, 42, 0.94); backdrop-filter: blur(12px);
                border: 1px solid rgba(255, 255, 255, 0.18);
                padding: 10px 24px; border-radius: 14px; text-align: center;
                color: #fff; min-width: 390px; max-width: 580px;
                box-shadow: 0 12px 32px rgba(0,0,0,0.45);
                z-index: 20;
            }}
            .inspector-name {{ font-size: 15.5px; font-weight: 800; color: #ffffff; }}
            .inspector-role {{ font-size: 11px; color: #cbd5e1; margin-top: 2px; }}
            .inspector-badge {{
                display: inline-block; margin-top: 6px; padding: 3px 14px;
                border-radius: 999px; font-size: 11px; font-weight: 700;
                background: #0284c7; color: #fff;
            }}
            .inspector-task {{
                font-size: 11.5px; color: #fde68a; margin-top: 6px;
                line-height: 1.38;
            }}

            .client-ticket {{
                position: absolute; top: 56px; right: 14px; width: 278px;
                background: rgba(15, 23, 42, 0.92); backdrop-filter: blur(12px);
                border: 1px solid rgba(99, 102, 241, 0.45);
                border-radius: 12px; padding: 12px 14px; color: #fff;
                box-shadow: 0 10px 28px rgba(0,0,0,0.4);
                transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.25s ease;
                z-index: 15;
            }}
            .client-ticket.collapsed {{
                transform: translateX(315px);
                opacity: 0;
                pointer-events: none;
            }}
            .ticket-header {{
                display: flex; justify-content: space-between; align-items: center;
                font-size: 10.5px; font-weight: 700; color: #818cf8;
                text-transform: uppercase; margin-bottom: 6px;
                padding-bottom: 5px; border-bottom: 1px solid rgba(255,255,255,0.12);
            }}
            .ticket-body p {{ font-size: 11px; color: #e2e8f0; margin-bottom: 5px; line-height: 1.35; }}
            .ticket-body b {{ color: #38bdf8; }}

            .cam-controls {{
                position: absolute; top: 14px; right: 14px;
                display: flex; gap: 6px; z-index: 20;
            }}
            .cam-btn {{
                background: rgba(15, 23, 42, 0.92); color: #e2e8f0;
                border: 1px solid rgba(255,255,255,0.22);
                padding: 6px 10px; border-radius: 8px; font-size: 11px; font-weight: 600;
                cursor: pointer; transition: 0.2s;
            }}
            .cam-btn:hover {{ background: #2563eb; color: #fff; border-color: #60a5fa; }}

            .bottom-bar {{
                position: absolute; bottom: 12px; left: 50%; transform: translateX(-50%);
                background: rgba(15, 23, 42, 0.9); color: #e2e8f0;
                padding: 7px 20px; border-radius: 999px; font-size: 11px;
                border: 1px solid rgba(56, 189, 248, 0.35); white-space: nowrap;
                z-index: 20;
            }}
            .bottom-bar b {{ color: #38bdf8; }}
        </style>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
        <script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
    </head>
    <body>
        <div id="canvas-container"></div>

        <div class="hud-brand">
            <h2>🏢 NEXUS 3D • FLOORPLAN</h2>
            <p>Phân khu rõ ràng • Họp bàn mượt mà 0 nháy hình</p>
            <div class="brand-footer">
                <div class="auto-pill" id="mode-pill">
                    <span class="pulse-dot"></span> <span id="mode-pill-text">ZONES MAPPED</span>
                </div>
                <button class="toggle-sidebar-btn" id="btn-toggle-left" onclick="toggleLeftSidebar()">◀ Thu gọn</button>
            </div>
        </div>

        <div class="inspector-card" id="inspector">
            <div class="inspector-name" id="ins-name">Toàn Cảnh Mặt Bằng Văn Phòng</div>
            <div class="inspector-role" id="ins-role">Giám đốc • Phòng họp • Kế toán • Hành chính • Kỹ thuật • Kinh doanh • Marketing</div>
            <div class="inspector-badge" id="ins-status">Sẵn sàng vận hành</div>
            <div class="inspector-task" id="ins-task">CHUỘT TRÁI XOAY • CHUỘT PHẢI TRƯỢT • CUỘN ZOOM • WASD ĐI DẠO</div>
        </div>

        <div class="cam-controls">
            <button class="cam-btn" onclick="resetCamera()">🎥 Toàn cảnh</button>
            <button class="cam-btn" onclick="focusMeetingRoom()">🤝 Phòng họp</button>
            <button class="cam-btn" onclick="focusActiveAgent()">⚡ Soi nhân sự</button>
            <button class="cam-btn" id="btn-toggle-right" onclick="toggleRightTicket()">📩 Ẩn brief</button>
        </div>

        <div class="client-ticket" id="right-ticket">
            <div class="ticket-header">
                <span>📩 Brief Chiến Dịch</span>
                <span style="color:#34d399;">● LIVE</span>
            </div>
            <div class="ticket-body" id="ticket-content"></div>
        </div>

        <div class="hud-sidebar" id="left-sidebar">
            <div class="stats-row">
                <div class="stat-box"><b id="cnt-total">27</b><span>Vị trí</span></div>
                <div class="stat-box"><b id="cnt-work" style="color:#38bdf8;">0</b><span>Đang làm</span></div>
                <div class="stat-box"><b id="cnt-done" style="color:#4ade80;">0</b><span>Hoàn tất</span></div>
            </div>
            <div id="dept-list"></div>
        </div>

        <div class="bottom-bar">
            🖱️ <b>Giữ chuột trái</b>: Xoay • <b>Giữ chuột phải</b>: Trượt • <b>Cuộn</b>: Zoom • <b>W A S D</b>: Di chuyển
        </div>

        <script>
            const agentsData = {agents_json};
            const briefData = {brief_json};
            const initialActiveIdx = {active_index};
            const hasMeetingSequence = {meeting_flag};
            const meetingTurns = {turns_json};
            const turnDurationSec = {turn_duration_ms / 1000.0};

            // Quản lý trạng thái họp liên tục ngay trong WebGL (không reload iframe -> không bao giờ nháy màn hình)
            let currentPhase = hasMeetingSequence ? 'entering' : 'none'; // 'entering' | 'discussing' | 'returning' | 'none'
            let currentSpeakerIdx = -1;
            let currentSpeechText = "";
            let currentTurnNumber = 0;

            let leftCollapsed = false;
            function toggleLeftSidebar() {{
                leftCollapsed = !leftCollapsed;
                document.getElementById('left-sidebar').classList.toggle('collapsed', leftCollapsed);
                document.getElementById('btn-toggle-left').innerText = leftCollapsed ? '▶ Mở danh sách' : '◀ Thu gọn';
            }}

            let rightCollapsed = false;
            function toggleRightTicket() {{
                rightCollapsed = !rightCollapsed;
                document.getElementById('right-ticket').classList.toggle('collapsed', rightCollapsed);
                document.getElementById('btn-toggle-right').innerText = rightCollapsed ? '📩 Hiện brief' : '📩 Ẩn brief';
            }}

            const ticketEl = document.getElementById('ticket-content');
            if (briefData && briefData.topic) {{
                ticketEl.innerHTML = `
                    <p><b>Dự án:</b> ${{briefData.client || 'Dự án của tôi'}}</p>
                    <p><b>Yêu cầu:</b> ${{briefData.topic.slice(0, 160)}}</p>
                    <p><b>Kênh:</b> ${{briefData.platform}}</p>
                    <p><b>Ngân sách:</b> ${{briefData.budget_str}}</p>
                `;
            }} else {{
                ticketEl.innerHTML = `<p>Chưa nhập brief — hãy điền ở form bên dưới hoặc chat để chốt yêu cầu.</p>`;
            }}

            // ================= 1. SCENE, CAMERA & ORBIT CONTROLS =================
            const container = document.getElementById('canvas-container');
            const scene = new THREE.Scene();
            scene.background = new THREE.Color(0x0f172a);
            scene.fog = new THREE.Fog(0x0f172a, 62, 140);

            const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.1, 1000);
            if (hasMeetingSequence) {{
                camera.position.set(-10.5, 19.5, 4.0);
            }} else {{
                camera.position.set(0, 32, 42);
            }}

            const renderer = new THREE.WebGLRenderer({{ antialias: true, powerPreference: "high-performance" }});
            renderer.setSize(window.innerWidth, window.innerHeight);
            renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
            renderer.shadowMap.enabled = true;
            renderer.shadowMap.type = THREE.PCFSoftShadowMap;
            container.appendChild(renderer.domElement);

            const controls = new THREE.OrbitControls(camera, renderer.domElement);
            controls.target.set(hasMeetingSequence ? -13.5 : 0, hasMeetingSequence ? 1.1 : 0.5, hasMeetingSequence ? -17.4 : 0);
            controls.enableDamping = true;
            controls.dampingFactor = 0.065;
            controls.enableRotate = true;
            controls.rotateSpeed = 0.85;
            controls.enablePan = true;
            controls.panSpeed = 1.05;
            controls.screenSpacePanning = true;
            controls.enableZoom = true;
            controls.zoomSpeed = 1.15;
            controls.maxPolarAngle = Math.PI / 2 - 0.03;
            controls.minDistance = 2.0;
            controls.maxDistance = 95;
            controls.mouseButtons = {{
                LEFT: THREE.MOUSE.ROTATE,
                MIDDLE: THREE.MOUSE.DOLLY,
                RIGHT: THREE.MOUSE.PAN
            }};

            let isFlyingToTarget = false;
            let targetCamPos = camera.position.clone();
            let targetLookAt = controls.target.clone();

            controls.addEventListener('start', () => {{ isFlyingToTarget = false; }});

            const keysPressed = {{}};
            window.addEventListener('keydown', (e) => {{
                keysPressed[e.code] = true;
                if (['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'KeyQ', 'KeyE'].includes(e.code)) {{
                    isFlyingToTarget = false;
                }}
            }});
            window.addEventListener('keyup', (e) => {{ keysPressed[e.code] = false; }});

            // ================= 2. ÁNH SÁNG =================
            const hemiLight = new THREE.HemisphereLight(0xf8fafc, 0x334155, 1.0);
            hemiLight.position.set(0, 38, 0);
            scene.add(hemiLight);

            const dirLight = new THREE.DirectionalLight(0xffffff, 0.85);
            dirLight.position.set(18, 40, 22);
            dirLight.castShadow = true;
            dirLight.shadow.mapSize.width = 2048;
            dirLight.shadow.mapSize.height = 2048;
            const d = 42;
            dirLight.shadow.camera.left = -d; dirLight.shadow.camera.right = d;
            dirLight.shadow.camera.top = d; dirLight.shadow.camera.bottom = -d;
            scene.add(dirLight);

            const meetingSpot = new THREE.PointLight(0xf59e0b, hasMeetingSequence ? 2.1 : 0.25, 24);
            meetingSpot.position.set(-13.5, 4.8, -17.4);
            scene.add(meetingSpot);

            // ================= 3. MẶT BẰNG & PHÒNG HỌP =================
            const outerFloor = new THREE.Mesh(
                new THREE.PlaneGeometry(76, 52),
                new THREE.MeshStandardMaterial({{ color: 0x111827, roughness: 0.85 }})
            );
            outerFloor.rotation.x = -Math.PI / 2;
            outerFloor.position.set(0, -0.02, 0);
            outerFloor.receiveShadow = true;
            scene.add(outerFloor);

            const innerFloor = new THREE.Mesh(
                new THREE.PlaneGeometry(72, 48),
                new THREE.MeshStandardMaterial({{ color: 0x172033, roughness: 0.78 }})
            );
            innerFloor.rotation.x = -Math.PI / 2;
            innerFloor.position.set(0, 0.0, 0);
            innerFloor.receiveShadow = true;
            scene.add(innerFloor);

            const meetingRug = new THREE.Mesh(
                new THREE.PlaneGeometry(13.6, 11.2),
                new THREE.MeshStandardMaterial({{
                    color: hasMeetingSequence ? 0x1e3a8a : 0x1e293b,
                    emissive: hasMeetingSequence ? 0x1d4ed8 : 0x000000,
                    emissiveIntensity: hasMeetingSequence ? 0.35 : 0,
                    roughness: 0.7
                }})
            );
            meetingRug.rotation.x = -Math.PI / 2;
            meetingRug.position.set(-13.5, 0.01, -17.75);
            scene.add(meetingRug);

            const partitionMat = new THREE.MeshStandardMaterial({{ color: 0x64748b, roughness: 0.5, metalness: 0.2 }});
            const doorMat = new THREE.MeshStandardMaterial({{ color: 0xb45309, roughness: 0.5 }});
            const windowMat = new THREE.MeshStandardMaterial({{ color: 0x2563eb, emissive: 0x1d4ed8, emissiveIntensity: 0.35, roughness: 0.2 }});
            const managerDeskMat = new THREE.MeshStandardMaterial({{ color: 0x4338ca, roughness: 0.45 }});
            const staffDeskMat = new THREE.MeshStandardMaterial({{ color: 0x0f766e, roughness: 0.45 }});
            const neutralBlockMat = new THREE.MeshStandardMaterial({{ color: 0x475569, roughness: 0.6 }});
            const chairMat = new THREE.MeshStandardMaterial({{ color: 0x334155, roughness: 0.6 }});

            function addWall(x, z, w, d, h = 2.4) {{
                const wall = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), partitionMat);
                wall.position.set(x, h / 2, z);
                wall.castShadow = true;
                wall.receiveShadow = true;
                scene.add(wall);
            }}

            function addDoor(x, z, w = 2.4, d = 0.25) {{
                const door = new THREE.Mesh(new THREE.BoxGeometry(w, 1.95, d), doorMat);
                door.position.set(x, 0.975, z);
                door.castShadow = true;
                scene.add(door);
            }}

            function addWindow(x, z, w, d) {{
                const win = new THREE.Mesh(new THREE.BoxGeometry(w, 1.3, d), windowMat);
                win.position.set(x, 1.4, z);
                scene.add(win);
            }}

            function addTree(x, z, scale = 1.0) {{
                const g = new THREE.Group();
                g.position.set(x, 0, z);
                const pot = new THREE.Mesh(
                    new THREE.CylinderGeometry(0.55 * scale, 0.42 * scale, 0.72 * scale, 16),
                    new THREE.MeshStandardMaterial({{ color: 0x3f6212, roughness: 0.6 }})
                );
                pot.position.y = 0.36 * scale;
                const crown = new THREE.Mesh(
                    new THREE.SphereGeometry(1.0 * scale, 18, 16),
                    new THREE.MeshStandardMaterial({{ color: 0x65a30d, roughness: 0.7 }})
                );
                crown.position.y = 1.4 * scale;
                crown.castShadow = true;
                g.add(pot, crown);
                scene.add(g);
            }}

            function addRoomLabel(text, x, z, subtitle = "") {{
                const cvs = document.createElement('canvas');
                cvs.width = 512; cvs.height = 108;
                const ctx = cvs.getContext('2d');
                ctx.fillStyle = 'rgba(15, 23, 42, 0.85)';
                ctx.beginPath(); ctx.roundRect(12, 10, 488, 88, 16); ctx.fill();
                ctx.strokeStyle = 'rgba(148, 163, 184, 0.5)';
                ctx.lineWidth = 3; ctx.stroke();

                ctx.fillStyle = '#f8fafc';
                ctx.font = 'bold 29px Segoe UI, sans-serif';
                ctx.textAlign = 'center';
                ctx.fillText(text, 256, subtitle ? 50 : 65);

                if (subtitle) {{
                    ctx.fillStyle = '#fbbf24';
                    ctx.font = '700 18px Segoe UI, sans-serif';
                    ctx.fillText(subtitle, 256, 80);
                }}

                const tex = new THREE.CanvasTexture(cvs);
                const sprite = new THREE.Sprite(new THREE.SpriteMaterial({{ map: tex, transparent: true }}));
                sprite.position.set(x, 3.05, z);
                sprite.scale.set(5.2, 1.1, 1);
                scene.add(sprite);
            }}

            addWall(0, -24, 72.4, 0.35, 2.8);
            addWall(0, 24, 72.4, 0.35, 2.8);
            addWall(-36, 0, 0.35, 48.4, 2.8);
            addWall(36, 0, 0.35, 48.4, 2.8);

            addWall(0, -11.5, 72, 0.24, 2.3);
            addWall(0, 8.5, 72, 0.24, 2.3);

            addWall(-21, -17.75, 0.24, 12.5, 2.3);
            addWall(-6, -17.75, 0.24, 12.5, 2.3);
            addWall(15, -17.75, 0.24, 12.5, 2.3);

            addWall(-11, -1.5, 0.24, 20.0, 2.3);
            addWall(15, -1.5, 0.24, 20.0, 2.3);

            addWall(-14, 16.25, 0.24, 15.5, 2.3);
            addWall(2, 16.25, 0.24, 15.5, 2.3);
            addWall(16, 16.25, 0.24, 15.5, 2.3);
            addWall(26, 16.25, 0.22, 15.5, 2.3);

            addWindow(-28.5, -24.15, 4.6, 0.2);
            addWindow(-13.5, -24.15, 6.2, 0.2);
            addWindow(4.5, -24.15, 5.2, 0.2);
            addWindow(25.5, -24.15, 6.6, 0.2);
            addWindow(-36.15, -1.5, 0.2, 7.2);
            addWindow(36.15, -1.5, 0.2, 7.2);
            addWindow(21.0, 24.15, 3.0, 0.2);
            addWindow(31.0, 24.15, 3.0, 0.2);

            addDoor(-28.5, -11.5, 2.4, 0.25);
            addDoor(-13.5, -11.5, 2.6, 0.25);
            addDoor(4.5, -11.5, 2.4, 0.25);
            addDoor(25.5, -11.5, 2.4, 0.25);
            addDoor(-25.0, 8.5, 2.4, 0.25);
            addDoor(-6.0, 8.5, 2.4, 0.25);
            addDoor(9.0, 8.5, 2.4, 0.25);
            addDoor(21.0, 8.5, 2.0, 0.25);
            addDoor(31.0, 8.5, 2.0, 0.25);
            addDoor(-25.0, 24.0, 3.6, 0.3);

            addRoomLabel("Giám đốc (1)", -28.5, -22.2);
            addRoomLabel("Phòng họp", -13.5, -22.2, hasMeetingSequence ? "HỌP BÀN CHUYÊN SÂU" : "");
            addRoomLabel("Kế toán (4)", 4.5, -22.2);
            addRoomLabel("Hành chính (4)", 25.5, -22.2);
            addRoomLabel("Kỹ thuật (7)", -23.5, -10.2);
            addRoomLabel("Kinh doanh (6)", 2.0, -10.2);
            addRoomLabel("Marketing (4)", 25.5, -10.2);
            addRoomLabel("Sảnh • Lễ tân (1)", -25.0, 9.8);
            addRoomLabel("Pantry", -6.0, 9.8);
            addRoomLabel("Kho • In ấn", 9.0, 9.8, "Máy in");
            addRoomLabel("WC nam", 21.0, 9.8);
            addRoomLabel("WC nữ", 31.0, 9.8);

            const meetingTable = new THREE.Mesh(
                new THREE.BoxGeometry(7.6, 0.85, 2.8),
                new THREE.MeshStandardMaterial({{ color: 0x334155, roughness: 0.45 }})
            );
            meetingTable.position.set(-13.5, 0.425, -17.4);
            meetingTable.castShadow = true;
            scene.add(meetingTable);

            [-16.3, -14.9, -13.5, -12.1, -10.7].forEach((mx) => {{
                const cTop = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, 0.55, 14), chairMat);
                cTop.position.set(mx, 0.275, -19.4);
                const cBot = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, 0.55, 14), chairMat);
                cBot.position.set(mx, 0.275, -15.4);
                scene.add(cTop, cBot);
            }});

            const dirCabinet = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.3, 4.4), neutralBlockMat);
            dirCabinet.position.set(-23.2, 0.65, -17.2);
            dirCabinet.castShadow = true;
            scene.add(dirCabinet);

            const lobbyBench = new THREE.Mesh(new THREE.BoxGeometry(4.8, 0.65, 1.5), neutralBlockMat);
            lobbyBench.position.set(-18.5, 0.325, 20.5);
            lobbyBench.castShadow = true;
            scene.add(lobbyBench);

            const pantryCounter = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.95, 1.35), neutralBlockMat);
            pantryCounter.position.set(-6.0, 0.475, 12.4);
            pantryCounter.castShadow = true;
            scene.add(pantryCounter);

            const pantryTable = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.8, 2.2), neutralBlockMat);
            pantryTable.position.set(-6.0, 0.4, 18.8);
            pantryTable.castShadow = true;
            scene.add(pantryTable);

            const printShelf = new THREE.Mesh(new THREE.BoxGeometry(8.2, 1.2, 1.2), neutralBlockMat);
            printShelf.position.set(9.0, 0.6, 12.4);
            printShelf.castShadow = true;
            scene.add(printShelf);

            const printerUnit = new THREE.Mesh(
                new THREE.BoxGeometry(3.6, 1.15, 2.4),
                new THREE.MeshStandardMaterial({{ color: 0x64748b, roughness: 0.45 }})
            );
            printerUnit.position.set(9.0, 0.575, 19.0);
            printerUnit.castShadow = true;
            scene.add(printerUnit);

            [[18.4, 17.5], [23.5, 17.5], [28.5, 17.5], [33.5, 17.5]].forEach(([wx, wz]) => {{
                const stall = new THREE.Mesh(new THREE.BoxGeometry(3.0, 1.8, 3.4), neutralBlockMat);
                stall.position.set(wx, 0.9, wz);
                stall.castShadow = true;
                scene.add(stall);
            }});

            addTree(-33.8, -13.5, 1.0);
            addTree(-13.0, 6.2, 1.05);
            addTree(-16.0, 14.0, 1.0);

            // ================= 4. PHÂN BỔ 27 VỊ TRÍ & TỌA ĐỘ PHÒNG HỌP =================
            const roomAssignment = [
                {{ room: "Phòng Giám đốc", x: -30.2, z: -17.2, rot: 0, isManager: true }},
                {{ room: "Phòng Kế toán", x: -0.5, z: -18.8, rot: 0 }},
                {{ room: "Phòng Kế toán", x: 9.5, z: -18.8, rot: 0 }},
                {{ room: "Phòng Kế toán", x: -0.5, z: -14.2, rot: 0 }},
                {{ room: "Phòng Kế toán", x: 9.5, z: -14.2, rot: 0 }},
                {{ room: "Phòng Hành chính", x: 20.2, z: -18.8, rot: 0 }},
                {{ room: "Phòng Hành chính", x: 30.5, z: -18.8, rot: 0 }},
                {{ room: "Phòng Hành chính", x: 20.2, z: -14.2, rot: 0, isAssistant: true }},
                {{ room: "Phòng Hành chính", x: 30.5, z: -14.2, rot: 0, isCEO: true }},
                {{ room: "Phòng Kỹ thuật", x: -31.8, z: -6.4, rot: 0 }},
                {{ room: "Phòng Kỹ thuật", x: -26.2, z: -6.4, rot: 0 }},
                {{ room: "Phòng Kỹ thuật", x: -20.6, z: -6.4, rot: 0 }},
                {{ room: "Phòng Kỹ thuật", x: -15.0, z: -6.4, rot: 0 }},
                {{ room: "Phòng Kỹ thuật", x: -31.8, z: 2.2, rot: 0 }},
                {{ room: "Phòng Kỹ thuật", x: -26.2, z: 2.2, rot: 0 }},
                {{ room: "Phòng Kỹ thuật", x: -20.6, z: 2.2, rot: 0 }},
                {{ room: "Phòng Kinh doanh", x: -6.2, z: -6.4, rot: 0 }},
                {{ room: "Phòng Kinh doanh", x: 1.8, z: -6.4, rot: 0 }},
                {{ room: "Phòng Kinh doanh", x: 9.8, z: -6.4, rot: 0 }},
                {{ room: "Phòng Kinh doanh", x: -6.2, z: 2.2, rot: 0, isRebel: true }},
                {{ room: "Phòng Kinh doanh", x: 1.8, z: 2.2, rot: 0 }},
                {{ room: "Phòng Kinh doanh", x: 9.8, z: 2.2, rot: 0 }},
                {{ room: "Phòng Marketing", x: 20.2, z: -6.4, rot: 0 }},
                {{ room: "Phòng Marketing", x: 30.5, z: -6.4, rot: 0 }},
                {{ room: "Phòng Marketing", x: 20.2, z: 2.2, rot: 0 }},
                {{ room: "Phòng Marketing", x: 30.5, z: 2.2, rot: 0 }},
                {{ room: "Sảnh • Lễ tân", x: -29.5, z: 15.2, rot: Math.PI, isAssistant: true }},
            ];

            function getMeetingSpot(idx) {{
                const cx = -13.5;
                const cz = -17.4;
                if (idx < 14) {{
                    const angle = (idx / 14) * Math.PI * 2;
                    const mx = cx + Math.cos(angle) * 5.1;
                    const mz = cz + Math.sin(angle) * 2.75;
                    const faceAngle = Math.atan2(cx - mx, cz - mz) + Math.PI;
                    return {{ x: mx, z: mz, rotY: faceAngle }};
                }} else {{
                    const j = idx - 14;
                    const angle = ((j + 0.5) / 13) * Math.PI * 2;
                    const mx = cx + Math.cos(angle) * 6.25;
                    const mz = cz + Math.sin(angle) * 3.85;
                    const faceAngle = Math.atan2(cx - mx, cz - mz) + Math.PI;
                    return {{ x: mx, z: mz, rotY: faceAngle }};
                }}
            }}

            // ================= 5. BONG BÓNG CHAT 3D TRÊN ĐẦU TỪNG NHÂN SỰ =================
            const dotBubbleTex = (function() {{
                const cvs = document.createElement('canvas');
                cvs.width = 240; cvs.height = 110;
                const ctx = cvs.getContext('2d');
                ctx.fillStyle = 'rgba(30, 41, 59, 0.92)';
                ctx.beginPath(); ctx.roundRect(30, 16, 180, 66, 22); ctx.fill();
                ctx.beginPath(); ctx.moveTo(110, 82); ctx.lineTo(120, 100); ctx.lineTo(130, 82); ctx.closePath(); ctx.fill();
                ctx.strokeStyle = 'rgba(56, 189, 248, 0.8)';
                ctx.lineWidth = 3;
                ctx.beginPath(); ctx.roundRect(30, 16, 180, 66, 22); ctx.stroke();
                ctx.fillStyle = '#38bdf8';
                ctx.font = 'bold 32px Segoe UI, sans-serif';
                ctx.textAlign = 'center';
                ctx.fillText('• • •', 120, 59);
                const t = new THREE.CanvasTexture(cvs);
                t.minFilter = THREE.LinearFilter;
                return t;
            }})();

            function createPrimarySpeechTexture(speakerName, speechText) {{
                const cvs = document.createElement('canvas');
                cvs.width = 580; cvs.height = 186;
                const ctx = cvs.getContext('2d');

                ctx.fillStyle = 'rgba(15, 23, 42, 0.97)';
                ctx.beginPath();
                ctx.roundRect(14, 10, 552, 142, 24);
                ctx.fill();

                ctx.beginPath();
                ctx.moveTo(272, 152);
                ctx.lineTo(290, 178);
                ctx.lineTo(308, 152);
                ctx.closePath();
                ctx.fill();

                ctx.strokeStyle = '#fbbf24';
                ctx.lineWidth = 4;
                ctx.beginPath();
                ctx.roundRect(14, 10, 552, 142, 24);
                ctx.stroke();

                ctx.fillStyle = '#fbbf24';
                ctx.font = 'bold 21px Segoe UI, sans-serif';
                ctx.textAlign = 'left';
                ctx.fillText(`💬 ${{speakerName}} đang nói:`, 34, 44);

                ctx.fillStyle = '#ffffff';
                ctx.font = '600 22px Segoe UI, sans-serif';
                const words = (speechText || 'Đang phân tích phương án...').split(' ');
                let line1 = '', line2 = '';
                for (const w of words) {{
                    if ((line1 + ' ' + w).trim().length <= 38) {{
                        line1 = (line1 + ' ' + w).trim();
                    }} else if ((line2 + ' ' + w).trim().length <= 38) {{
                        line2 = (line2 + ' ' + w).trim();
                    }} else {{
                        if (!line2.endsWith('...')) line2 = line2.slice(0, 35) + '...';
                        break;
                    }}
                }}
                ctx.fillText(line1, 34, 84);
                if (line2) ctx.fillText(line2, 34, 118);

                const tex = new THREE.CanvasTexture(cvs);
                tex.minFilter = THREE.LinearFilter;
                return tex;
            }}

            function createScreenController(agent, index) {{
                const canvas = document.createElement('canvas');
                canvas.width = 256; canvas.height = 156;
                const ctx = canvas.getContext('2d');
                const texture = new THREE.CanvasTexture(canvas);
                texture.minFilter = THREE.LinearFilter;

                function update(t) {{
                    const inMeetingNow = (currentPhase === 'entering' || currentPhase === 'discussing');
                    const state = inMeetingNow ? 'DISCUSSING' : agent.state;
                    ctx.clearRect(0, 0, 256, 156);

                    if (state === 'WORKING') {{
                        ctx.fillStyle = '#090d16'; ctx.fillRect(0, 0, 256, 156);
                        ctx.fillStyle = '#1e293b'; ctx.fillRect(0, 0, 256, 20);
                        ctx.fillStyle = '#38bdf8'; ctx.font = 'bold 9px monospace';
                        ctx.fillText('NODE_' + (index + 1) + ' // ACTIVE', 10, 13);

                        const palette = ['#38bdf8', '#a78bfa', '#34d399', '#fbbf24'];
                        const shift = Math.floor(t * 6) % 6;
                        for (let r = 0; r < 6; r++) {{
                            const w = 32 + ((r + shift + index) * 23) % 92;
                            ctx.fillStyle = palette[(r + index) % palette.length];
                            ctx.fillRect(10, 28 + r * 14, w, 6);
                        }}
                    }} else if (state === 'DISCUSSING') {{
                        ctx.fillStyle = '#171204'; ctx.fillRect(0, 0, 256, 156);
                        ctx.fillStyle = '#fbbf24'; ctx.font = 'bold 14px sans-serif'; ctx.textAlign = 'center';
                        ctx.fillText('🤝 IN MEETING', 128, 82);
                        ctx.textAlign = 'left';
                    }} else if (state === 'DONE') {{
                        ctx.fillStyle = '#052e16'; ctx.fillRect(0, 0, 256, 156);
                        ctx.fillStyle = '#4ade80'; ctx.font = 'bold 16px sans-serif'; ctx.textAlign = 'center';
                        ctx.fillText('✔ DONE', 128, 84);
                        ctx.textAlign = 'left';
                    }} else {{
                        ctx.fillStyle = '#0f172a'; ctx.fillRect(0, 0, 256, 156);
                        ctx.fillStyle = '#64748b'; ctx.font = 'bold 11px monospace'; ctx.textAlign = 'center';
                        ctx.fillText('STANDBY', 128, 82);
                        ctx.textAlign = 'left';
                    }}
                    texture.needsUpdate = true;
                }}
                update(0);
                return {{ texture, update }};
            }}

            function createFloatingTagTexture(agent, roomName) {{
                const cvs = document.createElement('canvas');
                cvs.width = 380; cvs.height = 92;
                const ctx = cvs.getContext('2d');
                ctx.fillStyle = 'rgba(15, 23, 42, 0.88)';
                ctx.beginPath(); ctx.roundRect(10, 10, 360, 72, 14); ctx.fill();
                ctx.strokeStyle = 'rgba(56, 189, 248, 0.65)';
                ctx.lineWidth = 3; ctx.stroke();

                ctx.fillStyle = '#ffffff'; ctx.font = 'bold 21px Segoe UI, sans-serif'; ctx.textAlign = 'center';
                ctx.fillText(agent.person_name, 190, 38);
                ctx.fillStyle = '#7dd3fc';
                ctx.font = '600 14px Segoe UI, sans-serif';
                ctx.fillText(roomName, 190, 65);
                return new THREE.CanvasTexture(cvs);
            }}

            const characterMeshes = [];
            const clickableObjects = [];

            function createWorkstationAndAgent(agent, pos, index) {{
                const deskGroup = new THREE.Group();
                deskGroup.position.set(pos.x, 0, pos.z);
                deskGroup.rotation.y = pos.rot || 0;

                const isDirector = index === 0 || !!pos.isCEO;
                const isAssistantOrReception = !!pos.isAssistant;
                const isRebel = !!pos.isRebel;
                const wearsHeadsetByRole = (pos.room === "Phòng Kỹ thuật" || pos.room === "Phòng Marketing" || isRebel);

                const topMat = (pos.isManager || isDirector) ? managerDeskMat : staffDeskMat;
                const deskW = pos.isManager ? 3.4 : 2.55;
                const deskD = pos.isManager ? 1.45 : 1.25;

                const deskTop = new THREE.Mesh(new THREE.BoxGeometry(deskW, 0.12, deskD), topMat);
                deskTop.position.set(0, 1.05, -0.42);
                deskTop.castShadow = true; deskTop.receiveShadow = true;
                deskGroup.add(deskTop);

                const legMat = new THREE.MeshStandardMaterial({{ color: 0x1e293b, metalness: 0.4, roughness: 0.4 }});
                const lx = deskW * 0.43;
                [[-lx, -0.92], [lx, -0.92], [-lx, 0.08], [lx, 0.08]].forEach(([px, pz]) => {{
                    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.09, 1.05, 0.09), legMat);
                    leg.position.set(px, 0.525, pz);
                    deskGroup.add(leg);
                }});

                const stand = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.3, 0.14), legMat);
                stand.position.set(0, 1.25, -0.62);
                deskGroup.add(stand);

                const monitorFrame = new THREE.Mesh(
                    new THREE.BoxGeometry(1.22, 0.74, 0.07),
                    new THREE.MeshStandardMaterial({{ color: 0x0f172a }})
                );
                monitorFrame.position.set(0, 1.68, -0.62);
                monitorFrame.castShadow = true;
                deskGroup.add(monitorFrame);

                const screenCtrl = createScreenController(agent, index);
                const screen = new THREE.Mesh(
                    new THREE.PlaneGeometry(1.12, 0.64),
                    new THREE.MeshBasicMaterial({{ map: screenCtrl.texture }})
                );
                screen.position.set(0, 1.68, -0.58);
                deskGroup.add(screen);

                const chairGroup = new THREE.Group();
                chairGroup.position.set(0, 0, 0.45);
                const chairSeat = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.14, 16), chairMat);
                chairSeat.position.y = 0.58;
                const chairStem = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.28, 0.52, 12), legMat);
                chairStem.position.y = 0.26;
                chairGroup.add(chairSeat, chairStem);
                deskGroup.add(chairGroup);

                const ringColor = agent.state === 'WORKING' ? 0x38bdf8 :
                                  agent.state === 'DISCUSSING' ? 0xf59e0b :
                                  agent.state === 'DONE' ? 0x4ade80 : 0x64748b;
                const statusRing = new THREE.Mesh(
                    new THREE.RingGeometry(0.68, 0.84, 24),
                    new THREE.MeshBasicMaterial({{ color: ringColor, side: THREE.DoubleSide, transparent: true, opacity: 0.82 }})
                );
                statusRing.rotation.x = -Math.PI / 2;
                statusRing.position.set(0, 0.02, 0.42);
                deskGroup.add(statusRing);
                scene.add(deskGroup);

                const homeOffset = new THREE.Vector3(0, 0.65, 0.42).applyAxisAngle(new THREE.Vector3(0, 1, 0), pos.rot || 0);
                const homeWorldPos = new THREE.Vector3(pos.x + homeOffset.x, 0.65, pos.z + homeOffset.z);
                const meetingSpot = getMeetingSpot(index);
                const meetingWorldPos = new THREE.Vector3(meetingSpot.x, 0.78, meetingSpot.z);

                const charGroup = new THREE.Group();
                charGroup.position.copy(homeWorldPos);
                charGroup.rotation.y = pos.rot || 0;

                const speakHalo = new THREE.Mesh(
                    new THREE.RingGeometry(0.55, 0.82, 28),
                    new THREE.MeshBasicMaterial({{
                        color: 0xfbbf24,
                        side: THREE.DoubleSide,
                        transparent: true,
                        opacity: 0.0
                    }})
                );
                speakHalo.rotation.x = -Math.PI / 2;
                speakHalo.position.set(0, -0.74, 0);
                charGroup.add(speakHalo);

                const torsoMat = new THREE.MeshStandardMaterial({{
                    color: isDirector ? 0x1e293b : (isRebel ? 0xe11d48 : (agent.color || 0x2563eb)),
                    roughness: isDirector ? 0.35 : 0.5
                }});
                const torso = new THREE.Mesh(
                    new THREE.CylinderGeometry(isDirector ? 0.3 : 0.27, isDirector ? 0.36 : 0.33, isDirector ? 0.8 : 0.76, 16),
                    torsoMat
                );
                torso.position.y = 0.4;
                torso.castShadow = true;
                charGroup.add(torso);

                if (isDirector) {{
                    const tie = new THREE.Mesh(
                        new THREE.BoxGeometry(0.08, 0.42, 0.05),
                        new THREE.MeshStandardMaterial({{ color: 0xf59e0b, metalness: 0.4, roughness: 0.3 }})
                    );
                    tie.position.set(0, 0.52, -0.31);
                    charGroup.add(tie);
                }}

                const headGroup = new THREE.Group();
                headGroup.position.y = isDirector ? 1.08 : 1.04;
                const head = new THREE.Mesh(
                    new THREE.SphereGeometry(0.3, 20, 20),
                    new THREE.MeshStandardMaterial({{ color: 0xf1c27d, roughness: 0.6 }})
                );
                head.castShadow = true;
                headGroup.add(head);

                const calmHairColors = [0x1e1b18, 0x292524, 0x172554, 0x3f2e21];
                const hairColor = isRebel ? 0xa855f7 : (isDirector ? 0x111827 : calmHairColors[index % calmHairColors.length]);
                const hairMat = new THREE.MeshStandardMaterial({{
                    color: hairColor,
                    emissive: isRebel ? 0x581c87 : 0x000000,
                    emissiveIntensity: isRebel ? 0.45 : 0,
                    roughness: 0.65
                }});

                const cap = new THREE.Mesh(
                    new THREE.SphereGeometry(0.315, 20, 16, 0, Math.PI * 2, 0, Math.PI * 0.55),
                    hairMat
                );
                cap.rotation.x = isAssistantOrReception ? 0.14 : -0.2;
                cap.position.y = 0.015;
                headGroup.add(cap);

                if ((wearsHeadsetByRole || isRebel) && !isDirector) {{
                    const hsMat = new THREE.MeshStandardMaterial({{
                        color: isRebel ? 0x22d3ee : 0x1e293b,
                        roughness: 0.35,
                        metalness: 0.3
                    }});
                    const band = new THREE.Mesh(new THREE.TorusGeometry(0.325, 0.022, 10, 24, Math.PI), hsMat);
                    band.rotation.z = -Math.PI / 2;
                    band.position.y = 0.02;
                    headGroup.add(band);
                }}

                const eyeMat = new THREE.MeshBasicMaterial({{ color: 0x0f172a }});
                const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.032, 8, 8), eyeMat);
                eyeL.position.set(-0.09, 0.02, -0.285);
                const eyeR = eyeL.clone();
                eyeR.position.x = 0.09;
                headGroup.add(eyeL, eyeR);
                charGroup.add(headGroup);

                const tagSprite = new THREE.Sprite(
                    new THREE.SpriteMaterial({{ map: createFloatingTagTexture(agent, pos.room), transparent: true }})
                );
                tagSprite.position.set(0, 1.65, 0);
                tagSprite.scale.set(1.85, 0.44, 1);
                charGroup.add(tagSprite);

                // Sprite bong bóng chat gắn sẵn trên đầu mỗi nhân sự (cập nhật động không cần reload scene)
                const speechSprite = new THREE.Sprite(
                    new THREE.SpriteMaterial({{ map: dotBubbleTex, transparent: true }})
                );
                speechSprite.position.set(0, 2.25, 0);
                speechSprite.scale.set(1.75, 0.55, 1);
                speechSprite.visible = false;
                charGroup.add(speechSprite);

                const armMat = new THREE.MeshStandardMaterial({{
                    color: isDirector ? 0x1e293b : (isRebel ? 0xe11d48 : (agent.color || 0x2563eb))
                }});
                const leftShoulder = new THREE.Group();
                leftShoulder.position.set(-0.36, 0.7, 0);
                const leftArm = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.06, 0.46, 10), armMat);
                leftArm.position.set(0, -0.18, -0.12);
                leftArm.rotation.x = Math.PI / 3;
                leftShoulder.add(leftArm);

                const rightShoulder = new THREE.Group();
                rightShoulder.position.set(0.36, 0.7, 0);
                const rightArm = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.06, 0.46, 10), armMat);
                rightArm.position.set(0, -0.18, -0.12);
                rightArm.rotation.x = Math.PI / 3;
                rightShoulder.add(rightArm);

                charGroup.add(leftShoulder, rightShoulder);
                scene.add(charGroup);

                torso.userData = {{ agentIndex: index }};
                head.userData = {{ agentIndex: index }};
                clickableObjects.push(torso, head);

                characterMeshes.push({{
                    charGroup, chairGroup, headGroup,
                    leftShoulder, rightShoulder, screenCtrl,
                    statusRing, speakHalo, speechSprite,
                    agent, pos, index, isDirector, isRebel,
                    homeWorldPos,
                    meetingWorldPos,
                    meetingRotY: meetingSpot.rotY,
                }});
            }}

            agentsData.forEach((ag, idx) => {{
                if (roomAssignment[idx]) createWorkstationAndAgent(ag, roomAssignment[idx], idx);
            }});

            // ================= 6. CẬP NHẬT LƯỢT PHÁT BIỂU MƯỢT MÀ KHÔNG NHÁY =================
            function applyMeetingTurnVisuals(phase, spkIdx, speechText, turnNum, totalTurns) {{
                currentPhase = phase;
                currentSpeakerIdx = spkIdx;
                currentSpeechText = speechText || "";
                currentTurnNumber = turnNum;

                const pill = document.getElementById('mode-pill');
                const pillTxt = document.getElementById('mode-pill-text');
                if (phase === 'entering' || phase === 'discussing' || phase === 'returning') {{
                    pill.classList.add('meeting');
                    pillTxt.innerText = phase === 'entering' ? 'ENTERING MEETING ROOM' :
                                        phase === 'discussing' ? `MEETING TURN ${{turnNum}}/${{totalTurns}}` :
                                        'RETURNING TO DESKS';
                }} else {{
                    pill.classList.remove('meeting');
                    pillTxt.innerText = 'ZONES MAPPED';
                }}

                characterMeshes.forEach((item, idx) => {{
                    const isPrimary = (phase === 'discussing' || phase === 'entering') && (idx === spkIdx);
                    item.speakHalo.material.opacity = isPrimary ? 0.95 : 0.0;

                    if (phase === 'discussing' || phase === 'entering') {{
                        if (isPrimary) {{
                            if (item.speechSprite.material.map && item.speechSprite.material.map !== dotBubbleTex) {{
                                item.speechSprite.material.map.dispose();
                            }}
                            item.speechSprite.material.map = createPrimarySpeechTexture(item.agent.person_name, speechText);
                            item.speechSprite.material.needsUpdate = true;
                            item.speechSprite.position.set(0, 2.58, 0);
                            item.speechSprite.scale.set(4.0, 1.28, 1);
                            item.speechSprite.visible = true;
                        }} else {{
                            item.speechSprite.material.map = dotBubbleTex;
                            item.speechSprite.material.needsUpdate = true;
                            item.speechSprite.position.set(0, 2.25, 0);
                            item.speechSprite.scale.set(1.75, 0.55, 1);
                            item.speechSprite.visible = ((idx + Math.max(0, turnNum)) % 4 === 0);
                        }}
                    }} else {{
                        item.speechSprite.visible = false;
                    }}
                }});

                document.querySelectorAll('.dept-item').forEach((el) => {{
                    const itemIdx = parseInt(el.getAttribute('data-idx') || '-1', 10);
                    el.classList.toggle('speaking', (phase === 'discussing' || phase === 'entering') && itemIdx === spkIdx);
                }});

                if (phase === 'returning') {{
                    document.getElementById('ins-name').innerText = 'Kết Thúc Cuộc Họp — 27 Nhân Sự Quay Trở Lại Vị Trí';
                    document.getElementById('ins-role').innerText = 'Đã thống nhất phương án chỉnh sửa • Các phòng ban đi bộ về bàn triển khai';
                    document.getElementById('ins-status').innerText = 'Đang quay về vị trí làm việc';
                    document.getElementById('ins-status').style.background = '#0284c7';
                    document.getElementById('ins-task').innerText = 'Tất cả nhân sự đang trở về đúng phòng ban để nâng cấp hồ sơ & UI...';
                }} else if (phase === 'entering' || phase === 'discussing') {{
                    const spkAgent = (spkIdx >= 0 && agentsData[spkIdx]) ? agentsData[spkIdx] : null;
                    document.getElementById('ins-name').innerText = spkAgent
                        ? `🎙️ ${{spkAgent.person_name}} (${{spkAgent.dept_name}})`
                        : 'Cuộc Họp Toàn Thể Tại Phòng Họp (27 Nhân Sự)';
                    document.getElementById('ins-role').innerText =
                        phase === 'entering'
                        ? 'Tập hợp 27 nhân sự vào Phòng họp trung tâm'
                        : `Phòng họp trung tâm • Lượt thảo luận ${{turnNum}}/${{totalTurns}}`;
                    document.getElementById('ins-status').innerText = phase === 'entering' ? 'Đang đi vào Phòng họp' : 'Đang họp bàn chuyên sâu';
                    document.getElementById('ins-status').style.background = '#d97706';
                    document.getElementById('ins-task').innerText = speechText ? `💬 “${{speechText}}”` : 'Đang thảo luận...';
                }}
            }}

            if (hasMeetingSequence && meetingTurns.length > 0) {{
                const firstTurn = meetingTurns[0];
                applyMeetingTurnVisuals(
                    'entering',
                    firstTurn.speaker_idx ?? 0,
                    "Mọi người tập trung vào Phòng họp ngay, khách vừa gửi góp ý cần bàn lại thật kỹ!",
                    0,
                    meetingTurns.length
                );

                // Sau 3.0s đi bộ vào phòng họp -> tự động chuyển mượt từng lượt thoại không reload trang
                setTimeout(() => {{
                    targetCamPos.set(-13.5, 13.8, -5.2);
                    targetLookAt.set(-13.5, 1.1, -17.4);
                    isFlyingToTarget = true;

                    meetingTurns.forEach((turn, idx) => {{
                        setTimeout(() => {{
                            applyMeetingTurnVisuals(
                                'discussing',
                                turn.speaker_idx ?? 0,
                                turn.speech || "",
                                idx + 1,
                                meetingTurns.length
                            );
                        }}, idx * {turn_duration_ms});
                    }});

                    // Sau khi nói xong lượt cuối -> toàn bộ 27 nhân sự đi bộ quay trở về bàn làm việc
                    setTimeout(() => {{
                        targetCamPos.set(0, 32, 42);
                        targetLookAt.set(0, 0.5, 0);
                        isFlyingToTarget = true;
                        applyMeetingTurnVisuals('returning', -1, "", meetingTurns.length + 1, meetingTurns.length);
                    }}, meetingTurns.length * {turn_duration_ms});
                }}, 3000);
            }}

            // ================= 7. HUD & CAMERA =================
            function selectAgent(idx, moveCam = true) {{
                const item = characterMeshes[idx];
                if (!item) return;

                const ag = item.agent;
                document.getElementById('ins-name').innerText = ag.person_name;
                document.getElementById('ins-role').innerText = item.pos.room + ' • ' + ag.dept_name;

                const badge = document.getElementById('ins-status');
                badge.innerText = ag.status_label;
                badge.style.background = ag.state === 'WORKING' ? '#2563eb' :
                                         ag.state === 'DISCUSSING' ? '#d97706' :
                                         ag.state === 'DONE' ? '#16a34a' : '#475569';

                document.getElementById('ins-task').innerText = ag.current_task;

                document.querySelectorAll('.dept-item').forEach((el) => {{
                    const itemIdx = parseInt(el.getAttribute('data-idx') || '-1', 10);
                    el.classList.toggle('active', itemIdx === idx);
                }});

                if (moveCam) {{
                    const p = item.charGroup.position;
                    targetCamPos.set(p.x + 1.8, 3.6, p.z + 3.8);
                    targetLookAt.set(p.x, 1.4, p.z);
                    isFlyingToTarget = true;
                }}
            }}

            function resetCamera() {{
                targetCamPos.set(0, 32, 42);
                targetLookAt.set(0, 0.5, 0);
                isFlyingToTarget = true;
            }}

            function focusMeetingRoom() {{
                targetCamPos.set(-13.5, 13.8, -5.2);
                targetLookAt.set(-13.5, 1.1, -17.4);
                isFlyingToTarget = true;
            }}

            function focusActiveAgent() {{
                if (currentPhase === 'discussing' && currentSpeakerIdx >= 0) {{
                    selectAgent(currentSpeakerIdx, true);
                    return;
                }}
                const workingIdx = agentsData.findIndex(a => a.state === 'WORKING' || a.state === 'DISCUSSING');
                selectAgent(workingIdx >= 0 ? workingIdx : 0, true);
            }}

            const listEl = document.getElementById('dept-list');
            let workCount = 0, doneCount = 0;

            const roomOrder = [
                "Phòng Giám đốc",
                "Phòng Kế toán",
                "Phòng Hành chính",
                "Phòng Kỹ thuật",
                "Phòng Kinh doanh",
                "Phòng Marketing",
                "Sảnh • Lễ tân"
            ];

            roomOrder.forEach((rName) => {{
                const members = agentsData
                    .map((ag, idx) => ({{ ag, idx, room: roomAssignment[idx]?.room || "Khác" }}))
                    .filter(x => x.room === rName);

                if (members.length === 0) return;

                const titleEl = document.createElement('div');
                titleEl.className = 'room-group-title';
                titleEl.innerText = `${{rName}} (${{members.length}})`;
                listEl.appendChild(titleEl);

                members.forEach(({{ ag, idx }}) => {{
                    if (hasMeetingSequence || ag.state === 'WORKING' || ag.state === 'DISCUSSING') workCount++;
                    if (!hasMeetingSequence && ag.state === 'DONE') doneCount++;

                    const dotColor = hasMeetingSequence ? '#f59e0b' :
                                     ag.state === 'WORKING' ? '#38bdf8' :
                                     ag.state === 'DISCUSSING' ? '#f59e0b' :
                                     ag.state === 'DONE' ? '#4ade80' : '#94a3b8';

                    const div = document.createElement('div');
                    div.className = 'dept-item';
                    div.setAttribute('data-idx', String(idx));
                    div.innerHTML = `
                        <div class="dept-info">
                            <span class="dot" style="background:${{dotColor}}"></span>
                            <div>
                                <div class="dept-name">${{idx + 1}}. ${{ag.person_name}}</div>
                                <div class="dept-role">${{ag.dept_name}}</div>
                            </div>
                        </div>
                        <span class="status-pill" style="background:${{dotColor}}25; color:${{dotColor}};">
                            ${{hasMeetingSequence ? 'Họp bàn' : ag.short_status}}
                        </span>
                    `;
                    div.onclick = () => selectAgent(idx, true);
                    listEl.appendChild(div);
                }});
            }});

            document.getElementById('cnt-total').innerText = agentsData.length;
            document.getElementById('cnt-work').innerText = workCount;
            document.getElementById('cnt-done').innerText = doneCount;

            if (!hasMeetingSequence) {{
                if (initialActiveIdx >= 0) {{
                    selectAgent(initialActiveIdx, true);
                }} else {{
                    selectAgent(0, false);
                }}
            }}

            const raycaster = new THREE.Raycaster();
            const mouse = new THREE.Vector2();
            let pointerDownPos = {{ x: 0, y: 0 }};
            window.addEventListener('pointerdown', (e) => {{ pointerDownPos = {{ x: e.clientX, y: e.clientY }}; }});
            window.addEventListener('pointerup', (event) => {{
                if (event.target.tagName !== 'CANVAS') return;
                const dist = Math.hypot(event.clientX - pointerDownPos.x, event.clientY - pointerDownPos.y);
                if (dist > 5) return;
                mouse.x = (event.clientX / window.innerWidth) * 2 - 1;
                mouse.y = -(event.clientY / window.innerHeight) * 2 + 1;
                raycaster.setFromCamera(mouse, camera);
                const hits = raycaster.intersectObjects(clickableObjects);
                if (hits.length > 0) {{
                    selectAgent(hits[0].object.userData.agentIndex, true);
                }}
            }});

            // ================= 8. ANIMATION LOOP =================
            const clock = new THREE.Clock();
            function animate() {{
                requestAnimationFrame(animate);
                const delta = Math.min(clock.getDelta(), 0.05);
                const t = clock.getElapsedTime();

                const moveSpeed = 18 * delta;
                const forward = new THREE.Vector3();
                camera.getWorldDirection(forward);
                forward.y = 0;
                if (forward.lengthSq() > 0.0001) forward.normalize();
                const right = new THREE.Vector3().crossVectors(forward, camera.up).normalize();

                let movedByKey = false;
                const moveVec = new THREE.Vector3(0, 0, 0);
                if (keysPressed['KeyW'] || keysPressed['ArrowUp'])    {{ moveVec.add(forward); movedByKey = true; }}
                if (keysPressed['KeyS'] || keysPressed['ArrowDown'])  {{ moveVec.sub(forward); movedByKey = true; }}
                if (keysPressed['KeyD'] || keysPressed['ArrowRight']) {{ moveVec.add(right);   movedByKey = true; }}
                if (keysPressed['KeyA'] || keysPressed['ArrowLeft'])  {{ moveVec.sub(right);   movedByKey = true; }}
                if (keysPressed['KeyE']) {{ moveVec.y += 1; movedByKey = true; }}
                if (keysPressed['KeyQ']) {{ moveVec.y -= 1; movedByKey = true; }}

                if (movedByKey) {{
                    moveVec.normalize().multiplyScalar(moveSpeed);
                    camera.position.add(moveVec);
                    controls.target.add(moveVec);
                    camera.position.x = THREE.MathUtils.clamp(camera.position.x, -42, 42);
                    camera.position.z = THREE.MathUtils.clamp(camera.position.z, -32, 36);
                    camera.position.y = THREE.MathUtils.clamp(camera.position.y, 1.5, 52);
                }}

                const inMeetingNow = (currentPhase === 'entering' || currentPhase === 'discussing');

                characterMeshes.forEach((item, i) => {{
                    item.screenCtrl.update(t);

                    const goalPos = inMeetingNow ? item.meetingWorldPos : item.homeWorldPos;
                    const distToGoal = item.charGroup.position.distanceTo(goalPos);
                    const shouldWalk = distToGoal > 0.14;

                    if (shouldWalk) {{
                        const walkSpeed = currentPhase === 'returning' ? 2.0 : 2.35;
                        const stepAlpha = Math.min(1.0, (walkSpeed + (i % 5) * 0.14) * delta);
                        item.charGroup.position.lerp(goalPos, stepAlpha);
                        item.charGroup.position.y = goalPos.y + Math.abs(Math.sin(t * 10 + i)) * 0.11;
                        const walkYaw = Math.atan2(
                            goalPos.x - item.charGroup.position.x,
                            goalPos.z - item.charGroup.position.z
                        ) + Math.PI;
                        item.charGroup.rotation.y = walkYaw;
                        item.leftShoulder.rotation.x = Math.sin(t * 10 + i) * 0.45;
                        item.rightShoulder.rotation.x = -Math.sin(t * 10 + i) * 0.45;
                        item.headGroup.rotation.y = 0;
                    }} else {{
                        item.charGroup.position.lerp(goalPos, 0.25);
                        const baseYaw = inMeetingNow ? item.meetingRotY : (item.pos.rot || 0);

                        if (inMeetingNow) {{
                            const isPrimary = (i === currentSpeakerIdx);
                            if (isPrimary) {{
                                item.charGroup.position.y = goalPos.y + Math.abs(Math.sin(t * 6.5)) * 0.08;
                                item.charGroup.rotation.y = baseYaw + Math.sin(t * 2.1) * 0.38;
                                item.headGroup.rotation.x = Math.sin(t * 5.0) * 0.16;
                                item.headGroup.rotation.y = Math.sin(t * 2.8) * 0.25;
                                item.leftShoulder.rotation.x = -0.65 + Math.sin(t * 6.2) * 0.42;
                                item.rightShoulder.rotation.x = -0.65 - Math.sin(t * 6.2) * 0.42;
                                const haloScale = 1.0 + Math.sin(t * 5.0) * 0.12;
                                item.speakHalo.scale.set(haloScale, haloScale, 1);
                                item.speechSprite.position.y = 2.58 + Math.sin(t * 4.0) * 0.05;
                            }} else {{
                                item.charGroup.rotation.y = THREE.MathUtils.lerp(
                                    item.charGroup.rotation.y,
                                    baseYaw + Math.sin(t * 1.4 + i) * 0.22,
                                    0.12
                                );
                                item.headGroup.rotation.x = Math.sin(t * 2.8 + i * 1.1) * 0.14;
                                item.headGroup.rotation.y = Math.sin(t * 1.6 + i * 0.9) * 0.24;
                                item.leftShoulder.rotation.x = -0.22 + Math.sin(t * 3.2 + i) * 0.15;
                                item.rightShoulder.rotation.x = -0.22 - Math.sin(t * 3.2 + i) * 0.15;
                                if (item.speechSprite.visible) {{
                                    item.speechSprite.position.y = 2.25 + Math.sin(t * 3.5 + i) * 0.04;
                                }}
                            }}
                        }} else {{
                            item.charGroup.rotation.y = THREE.MathUtils.lerp(item.charGroup.rotation.y, baseYaw, 0.12);
                            const state = item.agent.state;
                            let tCharX = 0, tHeadX = 0, tHeadY = 0, tArmX = 0;
                            if (item.isDirector) {{
                                tCharX = 0.02;
                                tHeadY = Math.sin(t * 0.9) * 0.14;
                                tArmX = 0.12;
                            }} else if (item.isRebel) {{
                                tHeadY = Math.sin(t * 3.6) * 0.35;
                                tArmX = -0.25 + Math.sin(t * 12) * 0.18;
                            }} else if (state === 'WORKING') {{
                                tCharX = -0.10;
                                tHeadX = 0.12; tHeadY = Math.sin(t * 2.2 + i) * 0.12;
                                tArmX = -0.18 + Math.sin(t * 16 + i) * 0.12;
                                const s = 1 + Math.sin(t * 4.5) * 0.07;
                                item.statusRing.scale.set(s, s, 1);
                            }} else if (state === 'DONE') {{
                                tCharX = 0.05; tHeadY = Math.sin(t * 1.1 + i) * 0.15; tArmX = 0.25;
                            }} else {{
                                tCharX = 0.12; tHeadY = Math.sin(t * 0.85 + i) * 0.3; tArmX = 0.32;
                            }}
                            item.charGroup.rotation.x = THREE.MathUtils.lerp(item.charGroup.rotation.x, tCharX, 0.08);
                            item.headGroup.rotation.x = THREE.MathUtils.lerp(item.headGroup.rotation.x, tHeadX, 0.1);
                            item.headGroup.rotation.y = THREE.MathUtils.lerp(item.headGroup.rotation.y, tHeadY, 0.1);
                            item.leftShoulder.rotation.x = THREE.MathUtils.lerp(item.leftShoulder.rotation.x, tArmX, 0.15);
                            item.rightShoulder.rotation.x = THREE.MathUtils.lerp(item.rightShoulder.rotation.x, -tArmX, 0.15);
                        }}
                    }}
                }});

                if (isFlyingToTarget) {{
                    camera.position.lerp(targetCamPos, 0.06);
                    controls.target.lerp(targetLookAt, 0.06);
                    if (camera.position.distanceTo(targetCamPos) < 0.08) isFlyingToTarget = false;
                }}

                controls.update();
                renderer.render(scene, camera);
            }}
            animate();

            window.addEventListener('resize', () => {{
                camera.aspect = window.innerWidth / window.innerHeight;
                camera.updateProjectionMatrix();
                renderer.setSize(window.innerWidth, window.innerHeight);
            }});
        </script>
    </body>
    </html>
    """
    components.html(html_code, height=height, scrolling=False)