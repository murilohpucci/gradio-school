from bson.objectid import ObjectId
from datetime import datetime
from typing import List
import gradio as gr
from pymongo import MongoClient
from pymongo.synchronous.collection import Collection
from pymongo.synchronous.database import Database

_client = MongoClient("mongodb://localhost:27017/")

def connect() -> Database:
    return _client.escola


def get_students_collection() -> Collection:
    return connect().alunos

class StudentCollection:

    def __init__(self, collection) -> None:
        self.collection = collection

    def list(self) -> List:
        results = list(self.collection.find())
        if len(results) == 0:
            self.insert("DELETE - Student example to init database", 10, "Data science")
            return self.list()
        return results

    def __collectionRows(self, collection: List, headers: List):
        rows = []
        for result in collection:
            row = [str(result[header]) for header in headers]
            rows.append(row)
        return rows

    def dataframe(self) -> tuple[List[str], List[List]]:
        results = self.list()
        headers = list(results[0].keys())
        return headers, self.__collectionRows(results, headers)

    def findDataframe(self, name: str, headers: List):
        results = list(self.collection.find({"nome": {"$regex": name, "$options": "i"}}))
        if len(results) == 0:
            return []
        return self.__collectionRows(results, headers)

    def insert(self, name: str, age: int, course: str):
        self.collection.insert_one({
            "nome": name,
            "idade": age,
            "curso": course,
            "data_cadastro": datetime.today().strftime("%Y-%m-%d"),
        })

    def delete(self, id: str) -> bool:
        if not id:
            return False
        try:
            r = self.collection.delete_one({"_id": ObjectId(id)})
            return r.deleted_count > 0
        except Exception:
            return False

    def collectionSize(self) -> str:
        return str(self.collection.count_documents({}))


def create_interface(collection: Collection):
    student = StudentCollection(collection)
    studentCollectionSize = student.collectionSize()
    studentKeys, studentRows = student.dataframe()

    def do_search(query: str):
        result = student.findDataframe(query, studentKeys)
        return result

    def do_df_select(evt: gr.SelectData):
        """Save the selected register inside the state"""
        if evt.selected and evt.row_value:
            return evt.row_value
        return None

    def do_delete(studentRow):
        print(studentRow)
        """Get the selected data from dataframe, delete in database and return the table updated"""
        if not studentRow:
            gr.Warning("Selecione um registro na tabela antes de deletar.")
            _, rows = student.dataframe()
            return rows, None

        # The first value is the id 
        ok = student.delete(studentRow[0])
        _, rows = student.dataframe()
        if ok:
            gr.Info(f"Aluno **{studentRow[1]} removido!")
        else:
            gr.Warning("Erro ao remover.")
        return rows, None, student.collectionSize()

    def do_create(nome: str, idade: int, curso: str) -> tuple:
        if not nome or not nome.strip():
            gr.Warning("Informe o nome do aluno")
            _, rows = student.dataframe()
            return rows, student.collectionSize()
        if idade is None or idade < 0:
            gr.Warning("Erro: idade inválida do aluno")
            _, rows = student.dataframe()
            return rows, student.collectionSize()
        try:
            student.insert(nome.strip(), int(idade), curso or "Data Science")
            _, rows = student.dataframe()
            gr.Info(f"Aluno {nome} cadastrado com sucesso!")
            return rows, student.collectionSize()
        except Exception as e:
            gr.Error(f"Erro ao cadastrar: {e}")
            _, rows = student.dataframe()
            return rows, student.collectionSize()

    # ========================= GRADIO INTERFACE ============================ #
    with gr.Blocks(title="Escola") as interface:
        studentSelected = gr.State(value=None)

        gr.Markdown("""
        # Sistema escolar

        - ➕ Cadastra aluno
        - 🔍 Busca aluno
        - 🗑️ Deleta alunos
        """)

        with gr.Tabs():
            # ========== List ========== #
            with gr.Tab("📖 Alunos", id=0):
                gr.Markdown("# Total")
                totalStudents = gr.Textbox(label="Total de alunos", value=studentCollectionSize)

                with gr.Row():
                    gr.Markdown("## Ações - Selecione um registro abaixo")
                with gr.Row():
                   with gr.Column():
                        deleteButton = gr.Button("🗑️ Deletar", variant="stop")

                with gr.Row():
                    with gr.Column(scale=5):
                        searchInput = gr.Textbox(
                            label="🔍 Pesquisar aluno",
                            placeholder="Digite o nome...",
                            lines=1,
                        )
                        searchButton = gr.Button("🔍 Pesquisar", variant="primary")

                with gr.Row():
                    table = gr.Dataframe(
                        value=studentRows,
                        headers=studentKeys,
                        label="Alunos",
                        interactive=False,
                    )

                table.select(fn=do_df_select, outputs=[studentSelected])

                searchButton.click(
                    fn=do_search,
                    inputs=[searchInput],
                    outputs=[table],
                )
                deleteButton.click(
                    fn=do_delete,
                    inputs=[studentSelected],
                    outputs=[table, studentSelected, totalStudents],
                )

            # ========== Create|Update ========== #
            with gr.Tab("✏️ Aluno", id=1):
                gr.Markdown("### Adicionar ou editar aluno ao sistema")

                with gr.Row():
                    with gr.Column(scale=3):
                        name = gr.Textbox(
                            label="Nome Completo",
                            placeholder="Ex: José Silva",
                            lines=1,
                        )
                        age = gr.Number(
                            label="Idade",
                            value=0,
                            minimum=0,
                            step=1,
                        )
                        course = gr.Dropdown(
                            label="Curso",
                            choices=["Data Science", "Economia"],
                        )
                        
                        createStudent = gr.Button("➕ Criar Aluno", variant="primary", size="lg", visible=True)

                createStudent.click(
                    fn=do_create,
                    inputs=[name, age, course],
                    outputs=[table, totalStudents],
                )

    return interface


if __name__ == "__main__":
    print("🚀 Iniciando...")
    collection = get_students_collection()
    interface = create_interface(collection)
    interface.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        quiet=False,
    )

