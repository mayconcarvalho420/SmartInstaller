import SwiftUI
import Network

struct ServiceHit: Identifiable {
    var id: String
    var name: String
    var service: String
    var diagnosis: String
}

final class Discovery: ObservableObject {
    @Published var hits: [ServiceHit] = []
    @Published var status = "Pronto para buscar."
    @Published var running = false
    private var browsers: [NWBrowser] = []
    private var results: [String: [ServiceHit]] = [:]
    private var states: [String: String] = [:]
    private var generation = UUID()
    static let types = ["_roku._tcp", "_googlecast._tcp", "_androidtvremote2._tcp", "_airplay._tcp", "_mediaremotetv._tcp"]
    private func diagnosis(_ service: String) -> String {
        switch service {
        case "_roku._tcp": return "Indício Roku; confirme TV ou player e loja oficial."
        case "_androidtvremote2._tcp": return "Indício Android TV; confirme modelo e Play Store."
        default: return "Serviço multimídia anunciado; tipo e compatibilidade não confirmados."
        }
    }
    func stop() {
        generation = UUID()
        browsers.forEach { $0.cancel() }
        browsers.removeAll()
        running = false
    }
    func start() {
        stop()
        hits = []; results = [:]; states = [:]
        running = true; status = "Buscando serviços Bonjour..."
        let token = generation
        for service in Self.types {
            let parameters = NWParameters.tcp
            parameters.includePeerToPeer = false
            let browser = NWBrowser(for: .bonjour(type: service, domain: "local."), using: parameters)
            browser.stateUpdateHandler = { [weak self] state in
                guard let self = self, self.generation == token else { return }
                switch state {
                case .failed(let error): self.states[service] = String(describing: error)
                case .waiting(let error): self.states[service] = String(describing: error)
                case .ready: self.states.removeValue(forKey: service)
                default: break
                }
                self.status = self.states.isEmpty ? "Buscando serviços Bonjour..." : "Alguns serviços indisponíveis; confira a permissão de rede local."
            }
            browser.browseResultsChangedHandler = { [weak self] found, _ in
                guard let self = self, self.generation == token else { return }
                self.results[service] = found.compactMap { result in
                    guard case let .service(name, type, domain, _) = result.endpoint else { return nil }
                    return ServiceHit(id: "\(name)|\(type)|\(domain)", name: name, service: type, diagnosis: self.diagnosis(service))
                }
                self.hits = self.results.values.flatMap { $0 }.sorted { $0.id < $1.id }
            }
            browsers.append(browser)
            browser.start(queue: .main)
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { [weak self] in
            guard let self = self, self.generation == token else { return }
            let partial = !self.states.isEmpty
            self.stop()
            self.status = "\(self.hits.count) anúncios de serviço. " + (partial ? "Busca parcial; confira permissões." : "A ausência de anúncio não prova ausência da TV.")
        }
    }
}

@main
struct SmartInstallerApp: App {
    var body: some Scene { WindowGroup { TechnicianView() } }
}

struct TechnicianView: View {
    @StateObject private var discovery = Discovery()
    @State private var confirm = false
    @State private var selected: ServiceHit?
    var body: some View {
        NavigationStack {
            List {
                Section {
                    Button("Buscar TVs na rede") { confirm = true }.disabled(discovery.running)
                    Text(discovery.status).font(.caption)
                    if discovery.running { Button("Cancelar") { discovery.stop() } }
                }
                Section("Serviços encontrados") {
                    ForEach(discovery.hits) { hit in
                        Button { selected = hit } label: {
                            VStack(alignment: .leading) {
                                Text(hit.name)
                                Text(hit.diagnosis).font(.caption)
                            }
                        }
                    }
                }
                if let hit = selected {
                    Section("Instalar SKY+") {
                        Text(hit.diagnosis)
                        Text("Use a loja oficial da TV. Este protótipo não instala remotamente nem coleta login.")
                        Link("Informações SKY+", destination: URL(string: "https://www.skymais.com.br/")!)
                    }
                }
                Section { Text("Protótipo Bonjour. Não substitui o scanner ICMP/SSDP e não resolve todos os IPs.").font(.caption) }
            }
            .navigationTitle("SmartInstaller")
            .confirmationDialog("Você possui autorização para esta rede?", isPresented: $confirm, titleVisibility: .visible) {
                Button("Confirmar e buscar") { selected = nil; discovery.start() }
                Button("Cancelar", role: .cancel) {}
            }
            .onDisappear { discovery.stop() }
        }
    }
}
