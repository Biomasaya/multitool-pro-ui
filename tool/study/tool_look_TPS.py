import sys
import random
import vtk
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QSpacerItem, QSizePolicy
)
from vtk.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor

# === グリッド・TPS計算の関数群（元コードほぼ流用） ===
def create_grid_points(nx, ny, spacing_x, spacing_y):
    points = vtk.vtkPoints()
    for j in range(ny+1):
        for i in range(nx+1):
            points.InsertNextPoint(i*spacing_x, j*spacing_y, 0)
    return points

def create_grid_lines(points, nx, ny):
    lines = vtk.vtkCellArray()
    for i in range(nx+1):
        for j in range(ny):
            segment = vtk.vtkLine()
            segment.GetPointIds().SetId(0, j*(nx+1) + i)
            segment.GetPointIds().SetId(1, (j+1)*(nx+1) + i)
            lines.InsertNextCell(segment)
    for j in range(ny+1):
        for i in range(nx):
            segment = vtk.vtkLine()
            segment.GetPointIds().SetId(0, j*(nx+1) + i)
            segment.GetPointIds().SetId(1, j*(nx+1) + i + 1)
            lines.InsertNextCell(segment)
    return lines

def create_grid_actor(points, lines):
    grid = vtk.vtkPolyData()
    grid.SetPoints(points)
    grid.SetLines(lines)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(grid)
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(0,0,0)
    actor.GetProperty().SetLineWidth(3)
    return actor, grid

def create_control_points_actor(points, indices, color, size=15):
    selected_points = vtk.vtkPoints()
    for idx in indices:
        selected_points.InsertNextPoint(points.GetPoint(idx))
    polydata = vtk.vtkPolyData()
    polydata.SetPoints(selected_points)
    glyphFilter = vtk.vtkVertexGlyphFilter()
    glyphFilter.SetInputData(polydata)
    glyphFilter.Update()
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(glyphFilter.GetOutputPort())
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(color)
    actor.GetProperty().SetPointSize(size)
    return actor, selected_points

def random_control_points(control_points, dx_range=(-15, 30), dy_range=(-15, 30)):
    new_control_points = vtk.vtkPoints()
    for i in range(control_points.GetNumberOfPoints()):
        x, y, z = control_points.GetPoint(i)
        dx = random.uniform(*dx_range)
        dy = random.uniform(*dy_range)
        new_control_points.InsertNextPoint(x + dx, y + dy, z)
    return new_control_points

def get_transformed_points(points, tps):
    transformed_points = vtk.vtkPoints()
    for i in range(points.GetNumberOfPoints()):
        p = points.GetPoint(i)
        p2 = [0,0,0]
        tps.TransformPoint(p, p2)
        transformed_points.InsertNextPoint(p2)
    return transformed_points

# === PyQt5+VTK可視化GUIクラス ===
class TPSLookGUI(QWidget):
    def __init__(self, nx=10, ny=6, spacing_x=20, spacing_y=20):
        super().__init__()
        self.setWindowTitle("TPS格子変形ビジュアライザ")
        self.resize(1100, 700)

        # --- グリッド・制御点・TPSパラメータ ---
        self.nx, self.ny = nx, ny
        self.spacing_x, self.spacing_y = spacing_x, spacing_y
        self.control_indices = [
            0, nx//2, nx, (ny//2)*(nx+1), (ny//2)*(nx+1)+nx//2,
            (ny//2)*(nx+1)+nx, ny*(nx+1), ny*(nx+1)+nx//4,
            ny*(nx+1)+(3*nx)//4, ny*(nx+1)+nx
        ]

        # --- レイアウト ---
        vbox = QVBoxLayout(self)
        self.setLayout(vbox)
        self.label = QLabel("TPS Thin Plate Spline 変形の可視化ツール", self)
        vbox.addWidget(self.label)

        # VTKウィジェット
        self.vtkWidget = QVTKRenderWindowInteractor(self)
        self.vtkWidget.setFixedHeight(800)
        self.vtkWidget.setFixedWidth(1000)
        vbox.addWidget(self.vtkWidget)

        # ボタン配置
        hbox = QHBoxLayout()
        self.btn_reset = QPushButton("再ランダム変形", self)
        self.btn_reset.clicked.connect(self.update_tps)
        self.btn_reset.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border-radius: 12px;
                padding: 10px 24px;
                font-size: 16px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
            QPushButton:pressed {
                background-color: #0D47A1;
            }
        """)
        hbox.addWidget(self.btn_reset)

        self.btn_save = QPushButton("PNG保存", self)
        self.btn_save.clicked.connect(self.save_image)
        self.btn_save.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border-radius: 12px;
                padding: 10px 24px;
                font-size: 16px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover {
                background-color: #388E3C;
            }
            QPushButton:pressed {
                background-color: #1B5E20;
            }
        """)
        hbox.addWidget(self.btn_save)

        self.btn_quit = QPushButton("終了", self)
        self.btn_quit.clicked.connect(self.close)
        self.btn_quit.setStyleSheet("""
            QPushButton {
                background-color: #F44336;
                color: white;
                border-radius: 12px;
                padding: 10px 24px;
                font-size: 16px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover {
                background-color: #D32F2F;
            }
            QPushButton:pressed {
                background-color: #B71C1C;
            }
        """)
        hbox.addWidget(self.btn_quit)
        vbox.addLayout(hbox)

        vbox.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))


        # VTKレンダラー初期化
        self.ren = vtk.vtkRenderer()
        self.ren.SetBackground(1,1,1)
        self.vtkWidget.GetRenderWindow().AddRenderer(self.ren)

        # TPSセットアップ
        self.setup_scene()

        self.vtkWidget.Initialize()
        self.vtkWidget.Start()

    def setup_scene(self):
        # --- アクター初期化・配置 ---
        self.ren.RemoveAllViewProps()

        # 格子生成
        self.points = create_grid_points(self.nx, self.ny, self.spacing_x, self.spacing_y)
        self.lines = create_grid_lines(self.points, self.nx, self.ny)
        self.grid_actor, _ = create_grid_actor(self.points, self.lines)
        self.control_actor, self.control_points = create_control_points_actor(self.points, self.control_indices, (1,0,0))

        # TPS変換＆格子アクターを生成
        self.update_tps(init=True)
        self.ren.ResetCamera()

    def update_tps(self, init=False):
        # 乱数シードは毎回変えてもOK
        random.seed()
        # 変形後制御点の生成
        new_control_points = random_control_points(self.control_points)
        # TPS thin plate spline
        tps = vtk.vtkThinPlateSplineTransform()
        tps.SetSourceLandmarks(self.control_points)
        tps.SetTargetLandmarks(new_control_points)
        tps.SetBasisToR2LogR()
        tps.Inverse()

        # 格子点をTPS変形
        transformed_points = get_transformed_points(self.points, tps)
        # 変形後格子アクター
        transformed_grid = vtk.vtkPolyData()
        transformed_grid.SetPoints(transformed_points)
        transformed_grid.SetLines(self.lines)
        transformed_mapper = vtk.vtkPolyDataMapper()
        transformed_mapper.SetInputData(transformed_grid)
        transformed_actor = vtk.vtkActor()
        transformed_actor.SetMapper(transformed_mapper)
        transformed_actor.GetProperty().SetColor(0,0,0)
        transformed_actor.GetProperty().SetLineWidth(3)

        # 変形後制御点
        transformed_control_points = vtk.vtkPoints()
        for idx in self.control_indices:
            transformed_control_points.InsertNextPoint(transformed_points.GetPoint(idx))
        transformed_control_actor, _ = create_control_points_actor(
            transformed_control_points, list(range(transformed_control_points.GetNumberOfPoints())), (1,0,0))

        # 位置調整：左側=元、右側=変形
        shift_x = (self.nx+2)*self.spacing_x
        self.grid_actor.SetPosition(0, 0, 0)
        self.control_actor.SetPosition(0, 0, 0)
        transformed_actor.SetPosition(shift_x, 0, 0)
        transformed_control_actor.SetPosition(shift_x, 0, 0)

        # シーン再描画
        self.ren.RemoveAllViewProps()
        self.ren.AddActor(self.grid_actor)
        self.ren.AddActor(self.control_actor)
        self.ren.AddActor(transformed_actor)
        self.ren.AddActor(transformed_control_actor)
        self.ren.SetBackground(1,1,1)
        self.vtkWidget.GetRenderWindow().Render()

    def save_image(self):
        # PNGとして保存
        w2if = vtk.vtkWindowToImageFilter()
        w2if.SetInput(self.vtkWidget.GetRenderWindow())
        w2if.Update()
        writer = vtk.vtkPNGWriter()
        writer.SetInputConnection(w2if.GetOutputPort())
        writer.SetFileName("tps_grid.png")
        writer.Write()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    gui = TPSLookGUI()
    gui.show()
    sys.exit(app.exec_())
