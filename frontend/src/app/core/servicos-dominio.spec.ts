import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { AdminService } from './admin.service';
import { ResidenciasService } from './residencias.service';
import { SimulacoesService } from './simulacoes.service';

describe('Serviços HTTP de domínio', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  it('ResidenciasService envia parâmetros e rotas corretas', () => {
    const svc = TestBed.inject(ResidenciasService);

    svc.listar(2, 50, 'u-1').subscribe();
    const r1 = http.expectOne((r) => r.url === '/api/v1/residencias');
    expect(r1.request.params.get('usuario_id')).toBe('u-1');
    r1.flush({ itens: [], total: 0, pagina: 2, tamanho: 50, paginas: 0 });

    svc.obter('res-1').subscribe();
    http.expectOne('/api/v1/residencias/res-1').flush({});

    svc.excluir('res-1').subscribe();
    expect(http.expectOne('/api/v1/residencias/res-1').request.method).toBe('DELETE');

    svc.listarCategorias('agua').subscribe();
    const cat = http.expectOne((r) => r.url === '/api/v1/categorias');
    expect(cat.request.params.get('recurso')).toBe('agua');
    cat.flush({ itens: [], total: 0, pagina: 1, tamanho: 100, paginas: 0 });

    svc.atualizarEquipamento('res-1', 'eq-1', { nome: 'TV Sala' }).subscribe();
    const eq = http.expectOne('/api/v1/residencias/res-1/equipamentos/eq-1');
    expect(eq.request.method).toBe('PATCH');
    eq.flush({});
  });

  it('SimulacoesService consulta e envia status opcional', () => {
    const svc = TestBed.inject(SimulacoesService);

    svc.obter('sim-1').subscribe();
    http.expectOne('/api/v1/simulacoes/sim-1').flush({});

    svc.listarRecomendacoes('sim-1', 'pendente').subscribe();
    const req = http.expectOne((r) => r.url === '/api/v1/simulacoes/sim-1/recomendacoes');
    expect(req.request.params.get('status')).toBe('pendente');
    req.flush([]);

    svc.listarNaoRecomendados('sim-1').subscribe();
    http.expectOne('/api/v1/simulacoes/sim-1/nao-recomendados').flush([]);
  });

  it('AdminService aplica filtros de usuários, categorias e simulações', () => {
    const svc = TestBed.inject(AdminService);

    svc.listarUsuarios({ busca: 'ana', papel: 'cliente', ativo: true }).subscribe();
    const u = http.expectOne((r) => r.url === '/api/v1/admin/usuarios');
    expect(u.request.params.get('busca')).toBe('ana');
    expect(u.request.params.get('papel')).toBe('cliente');
    expect(u.request.params.get('ativo')).toBe('true');
    u.flush({ itens: [], total: 0, pagina: 1, tamanho: 20, paginas: 0 });

    svc.atualizarCategoria('cat-1', { nome: 'Iluminação' }).subscribe();
    expect(http.expectOne('/api/v1/admin/categorias/cat-1').request.method).toBe('PATCH');

    svc.listarSimulacoes('ativa', 1, 10).subscribe();
    const s = http.expectOne((r) => r.url === '/api/v1/admin/simulacoes');
    expect(s.request.params.get('status')).toBe('ativa');
    s.flush({ itens: [], total: 0, pagina: 1, tamanho: 10, paginas: 0 });
  });
});
